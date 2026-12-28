import os
import threading
import time
from typing import Any, Dict, List, Optional

import chess.engine
from config import load_settings
from database import get_db

from services.stockfish_service import stockfish_service

RECYCLE_EVERY_N_GAMES = 100
MAX_CONSECUTIVE_ERRORS = 5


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

    def _counts(self) -> tuple[int, int, int]:
        with get_db() as conn:
            if self.player_id:
                rem = conn.execute(
                    "SELECT COUNT(*) AS c FROM games WHERE analyzed = 0 AND (white_player_id = ? OR black_player_id = ?)",
                    (self.player_id, self.player_id),
                ).fetchone()["c"]
                done = conn.execute(
                    "SELECT COUNT(*) AS c FROM games WHERE analyzed = 1 AND (white_player_id = ? OR black_player_id = ?)",
                    (self.player_id, self.player_id),
                ).fetchone()["c"]
                failed = conn.execute(
                    "SELECT COUNT(*) AS c FROM games WHERE analyzed = -1 AND (white_player_id = ? OR black_player_id = ?)",
                    (self.player_id, self.player_id),
                ).fetchone()["c"]
            else:
                rem = conn.execute("SELECT COUNT(*) AS c FROM games WHERE analyzed = 0").fetchone()["c"]
                done = conn.execute("SELECT COUNT(*) AS c FROM games WHERE analyzed = 1").fetchone()["c"]
                failed = conn.execute("SELECT COUNT(*) AS c FROM games WHERE analyzed = -1").fetchone()["c"]
        return rem, done, failed

    def status(self) -> Dict[str, Any]:
        rem, done, failed = self._counts()
        tot = rem + done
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
            "analyzed_games": done,
            "failed_games": failed,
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
                    """
                    SELECT id, white_name, black_name, date_played
                    FROM games
                    WHERE analyzed = 0 AND (white_player_id = ? OR black_player_id = ?)
                    ORDER BY date_played DESC, id DESC
                    LIMIT 1
                    """,
                    (self.player_id, self.player_id),
                ).fetchone()
            else:
                row = conn.execute(
                    """
                    SELECT id, white_name, black_name, date_played
                    FROM games
                    WHERE analyzed = 0
                    ORDER BY date_played DESC, id DESC
                    LIMIT 1
                    """
                ).fetchone()
        return dict(row) if row else None

    @staticmethod
    def _close_engine(engine: Optional[chess.engine.SimpleEngine]) -> None:
        if engine is not None:
            try:
                engine.quit()
            except Exception:
                pass

    def _worker(self) -> None:
        bg_threads = max(1, (os.cpu_count() or 4) // 2)
        engine: Optional[chess.engine.SimpleEngine] = None
        games_on_this_engine = 0
        consecutive_failed_ids: List[int] = []

        try:
            engine = stockfish_service.open_engine(threads=bg_threads, hash_mb=128)
            while not self._stop_event.is_set():
                if self._pause_event.is_set():
                    time.sleep(0.4)
                    continue

                nxt = self._next_game()
                if not nxt:
                    break

                if engine is None or games_on_this_engine >= RECYCLE_EVERY_N_GAMES:
                    self._close_engine(engine)
                    engine = stockfish_service.open_engine(threads=bg_threads, hash_mb=128)
                    games_on_this_engine = 0

                self.current_game = nxt
                t0 = time.perf_counter()
                try:
                    stockfish_service.analyze_game(nxt["id"], depth=self.depth, engine=engine, multipv=1)
                    self.processed_this_run += 1
                    games_on_this_engine += 1
                    consecutive_failed_ids.clear()
                    self._durations.append(time.perf_counter() - t0)
                except Exception:
                    # Recycle engine and retry this game once
                    self._close_engine(engine)
                    engine = None
                    games_on_this_engine = 0
                    try:
                        engine = stockfish_service.open_engine(threads=bg_threads, hash_mb=128)
                        stockfish_service.analyze_game(nxt["id"], depth=self.depth, engine=engine, multipv=1)
                        self.processed_this_run += 1
                        games_on_this_engine += 1
                        consecutive_failed_ids.clear()
                        self._durations.append(time.perf_counter() - t0)
                    except Exception as retry_exc:
                        self.errors_this_run += 1
                        self.last_error = f"Skipped game #{nxt['id']} (variant/engine error): {retry_exc}"
                        self._close_engine(engine)
                        engine = None

                        # Quarantine this game as -1 so the queue moves forward
                        with get_db() as conn:
                            conn.execute("UPDATE games SET analyzed = -1, analysis_depth = 0 WHERE id = ?", (nxt["id"],))
                        consecutive_failed_ids.append(nxt["id"])

                        # If 5 DIFFERENT games fail in a row, Stockfish itself is broken: revert them and stop
                        if len(consecutive_failed_ids) >= MAX_CONSECUTIVE_ERRORS:
                            with get_db() as conn:
                                placeholders = ",".join("?" for _ in consecutive_failed_ids)
                                conn.execute(
                                    f"UPDATE games SET analyzed = 0 WHERE id IN ({placeholders})",
                                    consecutive_failed_ids,
                                )
                            self.last_error = (
                                f"Stopped after {MAX_CONSECUTIVE_ERRORS} consecutive different games failed. "
                                f"Last: {retry_exc}"
                            )
                            break
                time.sleep(0.05)
        except Exception as exc:
            self.last_error = str(exc)
        finally:
            self._close_engine(engine)
            with self._lock:
                self.running = False
                self.paused = False
                self.current_game = None


analysis_queue = BackgroundAnalysisQueue()
