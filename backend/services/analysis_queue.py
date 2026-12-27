import os
import threading
import time
from typing import Any, Dict, Optional
from config import load_settings
from database import get_db
from services.stockfish_service import stockfish_service


class BackgroundAnalysisQueue:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()

        self.running = False
        self.paused = False
        self.player_id: Optional[int] = None
        self.depth: int = 12
        self.processed_this_run = 0
        self.errors_this_run = 0
        self.current_game: Optional[Dict[str, Any]] = None
        self.last_error: Optional[str] = None
        self._durations: list[float] = []

    def _counts(self) -> tuple[int, int]:
        with get_db() as conn:
            if self.player_id:
                rem = conn.execute(
                    "SELECT COUNT(*) AS c FROM games WHERE analyzed = 0 AND (white_player_id = ? OR black_player_id = ?)",
                    (self.player_id, self.player_id),
                ).fetchone()["c"]
                tot = conn.execute(
                    "SELECT COUNT(*) AS c FROM games WHERE white_player_id = ? OR black_player_id = ?",
                    (self.player_id, self.player_id),
                ).fetchone()["c"]
            else:
                rem = conn.execute("SELECT COUNT(*) AS c FROM games WHERE analyzed = 0").fetchone()["c"]
                tot = conn.execute("SELECT COUNT(*) AS c FROM games").fetchone()["c"]
        return rem, tot

    def status(self) -> Dict[str, Any]:
        rem, tot = self._counts()
        avg_sec = round(sum(self._durations[-25:]) / len(self._durations[-25:]), 2) if self._durations else None
        eta_sec = int(rem * avg_sec) if (avg_sec is not None and rem > 0) else None
        return {
            "running": self.running,
            "paused": self.paused,
            "player_id": self.player_id,
            "depth": self.depth,
            "processed_this_run": self.processed_this_run,
            "errors_this_run": self.errors_this_run,
            "remaining_unanalyzed": rem,
            "total_games": tot,
            "analyzed_games": max(0, tot - rem),
            "current_game": self.current_game,
            "avg_sec_per_game": avg_sec,
            "eta_seconds": eta_sec,
            "last_error": self.last_error,
        }

    def start(self, player_id: Optional[int] = None, depth: Optional[int] = None) -> Dict[str, Any]:
        with self._lock:
            settings = load_settings()
            self.depth = depth or int(settings.get("stockfish_bg_depth", 12))
            self.player_id = player_id
            if self.running:
                self.paused = False
                self._pause_event.clear()
                return self.status()

            self._stop_event.clear()
            self._pause_event.clear()
            self.running = True
            self.paused = False
            self.processed_this_run = 0
            self.errors_this_run = 0
            self.last_error = None
            self._durations = []
            self._thread = threading.Thread(target=self._worker, daemon=True)
            self._thread.start()
        return self.status()

    def pause(self) -> Dict[str, Any]:
        with self._lock:
            if self.running:
                self.paused = True
                self._pause_event.set()
        return self.status()

    def resume(self) -> Dict[str, Any]:
        with self._lock:
            if self.running:
                self.paused = False
                self._pause_event.clear()
        return self.status()

    def stop(self) -> Dict[str, Any]:
        with self._lock:
            self._stop_event.set()
            self._pause_event.clear()
            self.paused = False
        return self.status()

    def _next_game(self) -> Optional[Dict[str, Any]]:
        with get_db() as conn:
            if self.player_id:
                row = conn.execute(
                    '''
                    SELECT id, white_name, black_name, date_played
                    FROM games
                    WHERE analyzed = 0 AND (white_player_id = ? OR black_player_id = ?)
                    ORDER BY date_played DESC, id DESC
                    LIMIT 1
                    ''',
                    (self.player_id, self.player_id),
                ).fetchone()
            else:
                row = conn.execute(
                    '''
                    SELECT id, white_name, black_name, date_played
                    FROM games
                    WHERE analyzed = 0
                    ORDER BY date_played DESC, id DESC
                    LIMIT 1
                    '''
                ).fetchone()
        return dict(row) if row else None

    def _worker(self) -> None:
        engine = None
        try:
            # Cap CPU threads to half cores so laptop stays cool & responsive
            bg_threads = max(1, (os.cpu_count() or 4) // 2)
            engine = stockfish_service.open_engine(threads=bg_threads, hash_mb=128)
            while not self._stop_event.is_set():
                if self._pause_event.is_set():
                    time.sleep(0.4)
                    continue
                nxt = self._next_game()
                if not nxt:
                    break
                self.current_game = nxt
                t0 = time.perf_counter()
                try:
                    # Single-PV at Balanced Depth 12 is ~2x faster than multipv=2 and accurate for insights
                    stockfish_service.analyze_game(nxt["id"], depth=self.depth, engine=engine, multipv=1)
                    self.processed_this_run += 1
                    self._durations.append(time.perf_counter() - t0)
                except Exception as exc:
                    self.errors_this_run += 1
                    self.last_error = f"Game #{nxt['id']}: {exc}"
                    # Mark as skipped/analyzed so queue doesn't infinite-loop on a corrupted game
                    try:
                        with get_db() as conn:
                            conn.execute("UPDATE games SET analyzed=1, analysis_depth=0 WHERE id=?", (nxt["id"],))
                    except Exception:
                        pass
                # Brief yield so UI requests stay snappy
                time.sleep(0.05)
        except Exception as exc:
            self.last_error = str(exc)
        finally:
            if engine is not None:
                try:
                    engine.quit()
                except Exception:
                    pass
            with self._lock:
                self.running = False
                self.paused = False
                self.current_game = None


analysis_queue = BackgroundAnalysisQueue()
