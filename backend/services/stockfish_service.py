import json
import math
import os
import threading
from typing import Any, Dict, List, Optional
import chess
import chess.engine
from config import load_settings
from database import get_db
from services.opening_service import opening_service


def cp_to_win_pct(cp: Optional[int], mate_in: Optional[int]) -> float:
    if mate_in is not None:
        if mate_in == 0:
            # Checkmate already delivered on board; determine winner from cp sign
            return 100.0 if (cp or 0) > 0 else 0.0
        return 100.0 if mate_in > 0 else 0.0
    if cp is None:
        return 50.0
    clipped = max(-1500, min(1500, cp))
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * clipped)) - 1.0)


def move_accuracy_from_win_drop(win_drop: float) -> float:
    drop = max(0.0, win_drop)
    acc = 103.1668 * math.exp(-0.04354 * drop) - 3.1669
    return round(max(0.0, min(100.0, acc)), 2)


def classify_move(cp_loss: int, is_book: bool, is_best: bool) -> str:
    if is_book:
        return "book"
    if is_best or cp_loss <= 10:
        return "best"
    if cp_loss <= 30:
        return "excellent"
    if cp_loss <= 70:
        return "good"
    if cp_loss <= 140:
        return "inaccuracy"
    if cp_loss <= 280:
        return "mistake"
    return "blunder"


def score_to_white_cp_and_mate(score: chess.engine.PovScore) -> tuple[Optional[int], Optional[int]]:
    white_score = score.white()
    if white_score.is_mate():
        m = white_score.mate()
        cp_equiv = 10000 if (m is not None and m > 0) else -10000
        return cp_equiv, m
    return white_score.score(), None


class StockfishService:
    def __init__(self) -> None:
        self._interactive_lock = threading.Lock()
        self._interactive_engine: Optional[chess.engine.SimpleEngine] = None
        self._interactive_cfg_sig: Optional[tuple] = None

    def open_engine(self, threads: Optional[int] = None, hash_mb: Optional[int] = None) -> chess.engine.SimpleEngine:
        settings = load_settings()
        path = settings.get("stockfish_path", "")
        if not path or not os.path.isfile(path):
            raise FileNotFoundError(
                f"Stockfish binary not found at '{path}'. Run ./setup.sh or set the path in Settings."
            )
        engine = chess.engine.SimpleEngine.popen_uci(path)
        try:
            engine.configure({
                "Threads": int(threads or settings.get("stockfish_threads", 2)),
                "Hash": int(hash_mb or settings.get("stockfish_hash_mb", 256)),
            })
        except Exception:
            pass
        return engine

    def close_interactive_engine(self) -> None:
        with self._interactive_lock:
            if self._interactive_engine is not None:
                try:
                    self._interactive_engine.quit()
                except Exception:
                    pass
                self._interactive_engine = None
                self._interactive_cfg_sig = None

    def _get_interactive_engine(self) -> chess.engine.SimpleEngine:
        settings = load_settings()
        sig = (
            settings.get("stockfish_path", ""),
            int(settings.get("stockfish_threads", 2)),
            int(settings.get("stockfish_hash_mb", 256)),
        )
        if self._interactive_engine is not None and self._interactive_cfg_sig != sig:
            try:
                self._interactive_engine.quit()
            except Exception:
                pass
            self._interactive_engine = None

        if self._interactive_engine is None:
            self._interactive_engine = self.open_engine(threads=sig[1], hash_mb=sig[2])
            self._interactive_cfg_sig = sig
        return self._interactive_engine

    def test_engine(self) -> Dict[str, Any]:
        settings = load_settings()
        path = settings.get("stockfish_path", "")
        try:
            engine = self.open_engine()
            name = engine.id.get("name", "Stockfish")
            author = engine.id.get("author", "")
            engine.quit()
            return {"ok": True, "name": name, "author": author, "path": path}
        except Exception as exc:
            return {"ok": False, "error": str(exc), "path": path}

    def analyze_position(
        self, fen: str, depth: Optional[int] = None, multipv: Optional[int] = None
    ) -> Dict[str, Any]:
        settings = load_settings()
        depth = depth or int(settings.get("stockfish_default_depth", 16))
        multipv = multipv or int(settings.get("stockfish_multipv", 3))
        board = chess.Board(fen)

        if board.is_game_over():
            eval_cp = 0
            mate_in = None
            if board.is_checkmate():
                # Side to move is checkmated -> the opponent won
                eval_cp = -10000 if board.turn == chess.WHITE else 10000
                mate_in = 0
            return {
                "fen": fen,
                "depth": 0,
                "eval_cp": eval_cp,
                "mate_in": mate_in,
                "best_move_uci": None,
                "best_move_san": None,
                "lines": [],
                "game_over": True,
                "outcome": str(board.outcome().termination.name) if board.outcome() else "GAME_OVER",
            }

        with self._interactive_lock:
            for attempt in range(2):
                try:
                    engine = self._get_interactive_engine()
                    infos = engine.analyse(board, chess.engine.Limit(depth=depth), multipv=multipv)
                    break
                except Exception:
                    if self._interactive_engine is not None:
                        try:
                            self._interactive_engine.quit()
                        except Exception:
                            pass
                        self._interactive_engine = None
                    if attempt == 1:
                        raise

            if not isinstance(infos, list):
                infos = [infos]
            lines = []
            for info in infos:
                pv = info.get("pv", [])
                if not pv:
                    continue
                cp, mate_in = score_to_white_cp_and_mate(info["score"])
                tmp = board.copy()
                san_pv = []
                uci_pv = []
                for mv in pv[:8]:
                    san_pv.append(tmp.san(mv))
                    uci_pv.append(mv.uci())
                    tmp.push(mv)
                lines.append({
                    "multipv": info.get("multipv", len(lines) + 1),
                    "depth": info.get("depth", depth),
                    "eval_cp": cp,
                    "mate_in": mate_in,
                    "best_move_uci": uci_pv[0],
                    "best_move_san": san_pv[0],
                    "pv_san": san_pv,
                    "pv_uci": uci_pv,
                })
            top = lines[0] if lines else {}
            return {
                "fen": fen,
                "depth": top.get("depth", depth),
                "eval_cp": top.get("eval_cp", 0),
                "mate_in": top.get("mate_in"),
                "best_move_uci": top.get("best_move_uci"),
                "best_move_san": top.get("best_move_san"),
                "lines": lines,
                "game_over": False,
            }

    def analyze_game(
        self,
        game_id: int,
        depth: Optional[int] = None,
        engine: Optional[chess.engine.SimpleEngine] = None,
        multipv: int = 2,
    ) -> Dict[str, Any]:
        settings = load_settings()
        depth = depth or int(settings.get("stockfish_bg_depth", 12))

        with get_db() as conn:
            game = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
            if not game:
                raise ValueError(f"Game {game_id} not found")
            moves = conn.execute(
                "SELECT * FROM game_moves WHERE game_id = ? ORDER BY ply ASC", (game_id,)
            ).fetchall()

        if not moves:
            with get_db() as conn:
                conn.execute("UPDATE games SET analyzed=-1, analysis_depth=0 WHERE id=?", (game_id,))
            return {"game_id": game_id, "depth": depth, "skipped": True}

        owns_engine = engine is None
        if owns_engine:
            engine = self.open_engine()

        try:
            white_accs: List[float] = []
            black_accs: List[float] = []
            white_cpl: List[int] = []
            black_cpl: List[int] = []
            counts = {
                "blunders_white": 0, "blunders_black": 0,
                "mistakes_white": 0, "mistakes_black": 0,
                "inaccuracies_white": 0, "inaccuracies_black": 0,
            }
            book_plies = 0
            updates = []

            prev_board = chess.Board(moves[0]["fen_before"])
            prev_info = engine.analyse(prev_board, chess.engine.Limit(depth=depth), multipv=multipv)
            if not isinstance(prev_info, list):
                prev_info = [prev_info]

            for m in moves:
                ply = m["ply"]
                is_white = (ply % 2 == 1)
                board_before = chess.Board(m["fen_before"])
                board_after = chess.Board(m["fen_after"])

                top_before = prev_info[0]
                before_cp, before_mate = score_to_white_cp_and_mate(top_before["score"])
                best_pv = top_before.get("pv", [])
                best_move_uci = best_pv[0].uci() if best_pv else None
                best_move_san = board_before.san(best_pv[0]) if best_pv else None

                pv_list = []
                for inf in prev_info:
                    pv = inf.get("pv", [])
                    if not pv:
                        continue
                    c, mt = score_to_white_cp_and_mate(inf["score"])
                    tmp = board_before.copy()
                    s_pv = []
                    for mv in pv[:6]:
                        s_pv.append(tmp.san(mv))
                        tmp.push(mv)
                    pv_list.append({"move": s_pv[0], "uci": pv[0].uci(), "eval_cp": c, "mate_in": mt, "pv_san": s_pv})

                if board_after.is_game_over():
                    if board_after.is_checkmate():
                        after_cp = 10000 if is_white else -10000
                        after_mate = 0
                    else:
                        after_cp, after_mate = 0, None
                    next_info = None
                else:
                    next_info = engine.analyse(board_after, chess.engine.Limit(depth=depth), multipv=multipv)
                    if not isinstance(next_info, list):
                        next_info = [next_info]
                    after_cp, after_mate = score_to_white_cp_and_mate(next_info[0]["score"])

                b_cp = max(-1000, min(1000, before_cp or 0))
                a_cp = max(-1000, min(1000, after_cp or 0))
                cp_loss = max(0, (b_cp - a_cp) if is_white else (a_cp - b_cp))

                w_before = cp_to_win_pct(before_cp, before_mate)
                w_after = cp_to_win_pct(after_cp, after_mate)
                win_drop = max(0.0, (w_before - w_after) if is_white else ((100.0 - w_before) - (100.0 - w_after)))
                move_acc = move_accuracy_from_win_drop(win_drop)

                hit = opening_service.identify_position(m["fen_after"])
                is_book = 1 if (ply <= 18 and (hit is not None or m["is_book"])) else 0
                if is_book:
                    book_plies = max(book_plies, ply)

                cls = classify_move(cp_loss, bool(is_book), m["uci"] == best_move_uci)

                if is_white:
                    white_accs.append(move_acc)
                    white_cpl.append(cp_loss)
                    if cls == "blunder":
                        counts["blunders_white"] += 1
                    elif cls == "mistake":
                        counts["mistakes_white"] += 1
                    elif cls == "inaccuracy":
                        counts["inaccuracies_white"] += 1
                else:
                    black_accs.append(move_acc)
                    black_cpl.append(cp_loss)
                    if cls == "blunder":
                        counts["blunders_black"] += 1
                    elif cls == "mistake":
                        counts["mistakes_black"] += 1
                    elif cls == "inaccuracy":
                        counts["inaccuracies_black"] += 1

                updates.append((
                    after_cp, after_mate, best_move_uci, best_move_san, cp_loss, cls,
                    json.dumps(pv_list), is_book, hit["name"] if hit else m["opening_name"], m["id"]
                ))

                if next_info is not None:
                    prev_info = next_info

            white_acc = round(sum(white_accs) / len(white_accs), 1) if white_accs else None
            black_acc = round(sum(black_accs) / len(black_accs), 1) if black_accs else None
            white_acpl = round(sum(white_cpl) / len(white_cpl), 1) if white_cpl else None
            black_acpl = round(sum(black_cpl) / len(black_cpl), 1) if black_cpl else None

            with get_db() as conn:
                conn.executemany(
                    '''
                    UPDATE game_moves
                    SET eval_cp=?, mate_in=?, best_move_uci=?, best_move_san=?, cp_loss=?,
                        classification=?, pv_json=?, is_book=?, opening_name=?
                    WHERE id=?
                    ''',
                    updates,
                )
                conn.execute(
                    '''
                    UPDATE games
                    SET analyzed=1, analysis_depth=?, white_accuracy=?, black_accuracy=?,
                        white_acpl=?, black_acpl=?, blunders_white=?, blunders_black=?,
                        mistakes_white=?, mistakes_black=?, inaccuracies_white=?,
                        inaccuracies_black=?, book_plies=?
                    WHERE id=?
                    ''',
                    (
                        depth, white_acc, black_acc, white_acpl, black_acpl,
                        counts["blunders_white"], counts["blunders_black"],
                        counts["mistakes_white"], counts["mistakes_black"],
                        counts["inaccuracies_white"], counts["inaccuracies_black"],
                        book_plies, game_id,
                    ),
                )

            return {
                "game_id": game_id,
                "depth": depth,
                "white_accuracy": white_acc,
                "black_accuracy": black_acc,
                "white_acpl": white_acpl,
                "black_acpl": black_acpl,
                **counts,
                "book_plies": book_plies,
            }
        finally:
            if owns_engine and engine is not None:
                engine.quit()


stockfish_service = StockfishService()
