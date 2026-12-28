import json
import os
from collections import OrderedDict
from typing import Any, Dict, List, Optional, Tuple
import chess
import chess.polyglot
import httpx
from config import ECO_PATH, load_settings

EXPLORER_CACHE_MAX = 500


def normalize_fen(fen: str) -> str:
    parts = fen.split(" ")
    return " ".join(parts[:4])


class OpeningService:
    def __init__(self) -> None:
        self.fen_to_opening: Dict[str, Dict[str, Any]] = {}
        self.fen_to_children: Dict[str, List[Dict[str, Any]]] = {}
        self.all_openings: List[Dict[str, Any]] = []
        self._explorer_cache: OrderedDict[str, Dict[str, Any]] = OrderedDict()
        self._load_eco()

    def _cache_get(self, key: str) -> Optional[Dict[str, Any]]:
        val = self._explorer_cache.get(key)
        if val is not None:
            self._explorer_cache.move_to_end(key)
        return val

    def _cache_put(self, key: str, val: Dict[str, Any]) -> None:
        self._explorer_cache[key] = val
        self._explorer_cache.move_to_end(key)
        while len(self._explorer_cache) > EXPLORER_CACHE_MAX:
            self._explorer_cache.popitem(last=False)

    def _load_eco(self) -> None:
        if not ECO_PATH.exists():
            return
        raw = json.loads(ECO_PATH.read_text(encoding="utf-8"))
        self.all_openings = raw
        for item in raw:
            board = chess.Board()
            moves_san = item.get("moves", "").split()
            valid = True
            for san in moves_san:
                prev_key = normalize_fen(board.fen())
                try:
                    move = board.parse_san(san)
                except Exception:
                    valid = False
                    break
                uci = move.uci()
                board.push(move)
                children = self.fen_to_children.setdefault(prev_key, [])
                if not any(c["uci"] == uci for c in children):
                    children.append({
                        "san": san,
                        "uci": uci,
                        "next_fen": board.fen(),
                        "opening_name": item["name"],
                        "eco": item["eco"],
                        "source": "local_eco",
                    })
            if valid:
                final_key = normalize_fen(board.fen())
                existing = self.fen_to_opening.get(final_key)
                if not existing or len(moves_san) >= existing.get("ply_count", 0):
                    self.fen_to_opening[final_key] = {
                        **item,
                        "ply_count": len(moves_san),
                        "fen": board.fen(),
                    }

    def identify_position(self, fen: str) -> Optional[Dict[str, Any]]:
        return self.fen_to_opening.get(normalize_fen(fen))

    def identify_game_opening(self, san_moves: List[str]) -> Tuple[str, str, int]:
        board = chess.Board()
        eco = ""
        name = ""
        last_book_ply = 0
        for idx, san in enumerate(san_moves, start=1):
            try:
                move = board.parse_san(san)
                board.push(move)
            except Exception:
                break
            hit = self.identify_position(board.fen())
            if hit:
                eco = hit["eco"]
                name = hit["name"]
                last_book_ply = idx
            elif normalize_fen(board.fen()) in self.fen_to_children:
                last_book_ply = idx
        return eco, name, last_book_ply

    def get_polyglot_moves(self, fen: str) -> List[Dict[str, Any]]:
        settings = load_settings()
        book_path = settings.get("polyglot_book_path", "").strip()
        if not book_path or not os.path.isfile(book_path):
            return []
        board = chess.Board(fen)
        results = []
        try:
            with chess.polyglot.open_reader(book_path) as reader:
                entries = list(reader.find_all(board))
                total_weight = sum(e.weight for e in entries) or 1
                for e in entries[:10]:
                    san = board.san(e.move)
                    results.append({
                        "san": san,
                        "uci": e.move.uci(),
                        "weight": e.weight,
                        "frequency_pct": round(100.0 * e.weight / total_weight, 1),
                        "source": "polyglot",
                    })
        except Exception:
            return []
        return results

    async def get_explorer_data(
        self, fen: str, database: str = "lichess", ratings: str = "1600,1800,2000,2200", speeds: str = "blitz,rapid,classical"
    ) -> Dict[str, Any]:
        norm = normalize_fen(fen)
        local_opening = self.identify_position(fen)
        local_children = self.fen_to_children.get(norm, [])
        polyglot_moves = self.get_polyglot_moves(fen)

        settings = load_settings()
        online_data = None
        online_error = None
        if settings.get("lichess_explorer_enabled", True):
            cache_key = f"{database}:{ratings}:{speeds}:{norm}"
            cached = self._cache_get(cache_key)
            if cached is not None:
                online_data = cached
            else:
                url = "https://explorer.lichess.ovh/masters" if database == "masters" else "https://explorer.lichess.ovh/lichess"
                params = {"fen": fen, "moves": 10, "topGames": 4}
                if database != "masters":
                    params["ratings"] = ratings
                    params["speeds"] = speeds
                headers = {"User-Agent": "LocalChessCoach/4.0"}
                lichess_token = (settings.get("api_keys", {}) or {}).get("lichess", "").strip()
                if lichess_token:
                    headers["Authorization"] = f"Bearer {lichess_token}"
                try:
                    async with httpx.AsyncClient(timeout=5.0) as client:
                        resp = await client.get(url, params=params, headers=headers)
                        if resp.status_code == 200:
                            online_data = resp.json()
                            self._cache_put(cache_key, online_data)
                        elif resp.status_code == 401:
                            online_error = "Lichess Explorer requires a free Lichess API token (add in Settings)"
                        else:
                            online_error = f"Lichess Explorer HTTP {resp.status_code}"
                except Exception as exc:
                    online_error = f"Offline / Lichess unreachable: {type(exc).__name__}"

        merged_moves: List[Dict[str, Any]] = []
        seen_uci = set()

        if online_data and online_data.get("moves"):
            total_pos_games = (online_data.get("white", 0) + online_data.get("draws", 0) + online_data.get("black", 0)) or 1
            for m in online_data["moves"]:
                w, d, b = m.get("white", 0), m.get("draws", 0), m.get("black", 0)
                tot = (w + d + b) or 1
                uci = m.get("uci", "")
                seen_uci.add(uci)
                merged_moves.append({
                    "san": m.get("san"),
                    "uci": uci,
                    "games": tot,
                    "play_pct": round(100.0 * tot / total_pos_games, 1),
                    "white_pct": round(100.0 * w / tot, 1),
                    "draw_pct": round(100.0 * d / tot, 1),
                    "black_pct": round(100.0 * b / tot, 1),
                    "avg_rating": m.get("averageRating"),
                    "source": f"lichess_{database}",
                })

        for pm in polyglot_moves:
            if pm["uci"] not in seen_uci:
                seen_uci.add(pm["uci"])
                merged_moves.append({
                    "san": pm["san"],
                    "uci": pm["uci"],
                    "games": pm["weight"],
                    "play_pct": pm["frequency_pct"],
                    "white_pct": None,
                    "draw_pct": None,
                    "black_pct": None,
                    "source": "polyglot",
                })

        for lc in local_children:
            if lc["uci"] not in seen_uci:
                seen_uci.add(lc["uci"])
                merged_moves.append({
                    "san": lc["san"],
                    "uci": lc["uci"],
                    "games": None,
                    "play_pct": None,
                    "white_pct": None,
                    "draw_pct": None,
                    "black_pct": None,
                    "opening_name": lc["opening_name"],
                    "eco": lc["eco"],
                    "source": "local_eco",
                })

        opening_info = local_opening
        if not opening_info and online_data and online_data.get("opening"):
            opening_info = {
                "eco": online_data["opening"].get("eco", ""),
                "name": online_data["opening"].get("name", ""),
                "ideas": "",
                "style": "standard",
            }

        return {
            "fen": fen,
            "opening": opening_info,
            "is_book": bool(opening_info or merged_moves),
            "book_moves": merged_moves,
            "online_used": online_data is not None,
            "online_error": online_error,
            "top_games": (online_data or {}).get("topGames", [])[:4],
        }

    def list_catalog(self, query: str = "") -> List[Dict[str, Any]]:
        q = query.strip().lower()
        if not q:
            return self.all_openings
        return [
            o for o in self.all_openings
            if q in o["name"].lower() or q in o["eco"].lower() or q in o.get("style", "").lower() or q in o.get("ideas", "").lower()
        ]


opening_service = OpeningService()
