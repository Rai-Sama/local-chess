import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import numpy as np
from services.repertoire_data import ARCHETYPES, BOT_KEYWORDS


def is_unknown_or_bot_game(g: Dict[str, Any], opp_name: str) -> bool:
    tc = (g.get("time_class") or "unknown").lower()
    if tc == "unknown":
        return True
    opp_l = (opp_name or "").lower()
    ev_l = (g.get("event") or "").lower()
    if any(k in opp_l for k in BOT_KEYWORDS):
        return True
    if "casual" in ev_l and (not g.get("white_elo") or not g.get("black_elo")):
        return True
    return False


def parse_pgn_date(d: str) -> Optional[datetime]:
    if not d or len(d) < 10:
        return None
    try:
        return datetime.strptime(d[:10], "%Y.%m.%d").replace(tzinfo=timezone.utc)
    except Exception:
        return None


def parse_base_seconds(tc: str) -> Optional[float]:
    if not tc or tc in ("-", "?") or "/" in tc:
        return None
    try:
        return float(tc.split("+")[0])
    except Exception:
        return None


def wilson_lower_bound(wins: float, total: int, z: float = 1.28) -> float:
    if total == 0:
        return 0.0
    p = wins / total
    denom = 1 + z * z / total
    centre = p + z * z / (2 * total)
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total)
    return round(100.0 * (centre - margin) / denom, 1)


def cosine_sim_1d(a: np.ndarray, b: np.ndarray) -> float:
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0.0:
        return 0.0
    return float(np.dot(a, b) / denom)


def classify_archetype(vec: List[float]) -> str:
    player_vec = np.array(vec, dtype=float)
    best_arch = "Solid Positional Grinder"
    best_sim = -1.0
    for name, info in ARCHETYPES.items():
        sim = cosine_sim_1d(player_vec, np.array(info["vector"], dtype=float))
        if sim > best_sim:
            best_sim = sim
            best_arch = name
    return best_arch


def init_side_bucket() -> Dict[str, Any]:
    return {
        "games": 0, "analyzed_games": 0, "wins": 0, "draws": 0, "losses": 0,
        "accs": [], "acpls": [], "blunders": 0, "mistakes": 0, "inaccuracies": 0,
        "reached_winning": 0, "converted_winning": 0, "blown_winning": 0,
        "reached_losing": 0, "saved_losing": 0,
        "first_blunder_moves": [],
        "phases": {
            "opening": {"cpls": [], "blunders": 0, "moves": 0},
            "transition": {"cpls": [], "blunders": 0, "moves": 0},
            "middlegame": {"cpls": [], "blunders": 0, "moves": 0},
            "endgame": {"cpls": [], "blunders": 0, "moves": 0},
        },
    }


def finalize_side_bucket(b: Dict[str, Any]) -> Dict[str, Any]:
    g = b["games"]
    ag = b["analyzed_games"]
    win_rate = round(100.0 * b["wins"] / g, 1) if g else 0.0
    draw_rate = round(100.0 * b["draws"] / g, 1) if g else 0.0
    loss_rate = round(100.0 * b["losses"] / g, 1) if g else 0.0
    score_pct = round(100.0 * (b["wins"] + 0.5 * b["draws"]) / g, 1) if g else 0.0

    phases_out = []
    phase_labels = [
        ("opening", "Opening (1–10)"),
        ("transition", "Transition (11–15)"),
        ("middlegame", "Middlegame (16–25)"),
        ("endgame", "Endgame (26+)"),
    ]
    for key, label in phase_labels:
        p = b["phases"][key]
        mv_cnt = p["moves"]
        avg_cpl = round(float(np.mean(p["cpls"])), 1) if p["cpls"] else None
        acc_est = round(max(0.0, min(100.0, 100.0 - (avg_cpl * 0.42))), 1) if avg_cpl is not None else None
        bl_per_100 = round(100.0 * p["blunders"] / mv_cnt, 1) if mv_cnt >= 5 else None
        phases_out.append({
            "phase": key,
            "label": label,
            "moves": mv_cnt,
            "avg_cpl": avg_cpl,
            "accuracy_est": acc_est,
            "blunders": p["blunders"],
            "blunders_per_100": bl_per_100,
        })

    return {
        "games": g,
        "analyzed_games": ag,
        "wins": b["wins"],
        "draws": b["draws"],
        "losses": b["losses"],
        "win_rate_pct": win_rate,
        "draw_rate_pct": draw_rate,
        "loss_rate_pct": loss_rate,
        "score_pct": score_pct,
        "avg_accuracy": round(float(np.mean(b["accs"])), 1) if b["accs"] else None,
        "avg_acpl": round(float(np.mean(b["acpls"])), 1) if b["acpls"] else None,
        "blunders_per_game": round(b["blunders"] / ag, 2) if ag else None,
        "mistakes_per_game": round(b["mistakes"] / ag, 2) if ag else None,
        "avg_first_blunder_move": round(float(np.mean(b["first_blunder_moves"])), 1) if b["first_blunder_moves"] else None,
        "advantage_capitalization": {
            "reached_winning": b["reached_winning"],
            "converted_wins": b["converted_winning"],
            "blown_wins": b["blown_winning"],
            "conversion_pct": round(100.0 * b["converted_winning"] / b["reached_winning"], 1) if b["reached_winning"] else None,
        },
        "resourcefulness": {
            "reached_losing": b["reached_losing"],
            "saved_games": b["saved_losing"],
            "save_pct": round(100.0 * b["saved_losing"] / b["reached_losing"], 1) if b["reached_losing"] else None,
        },
        "phases": phases_out,
    }
