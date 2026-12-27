import math
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import StandardScaler
from database import get_db
from services.opening_service import opening_service

BOT_KEYWORDS = ("stockfish", "lichess ai", "maia", "komodo", "leela", "bot", "computer", "anonymous")

ARCHETYPES = {
    "Tactical Attacker": {
        "vector": [90, 55, 60, 75, 55, 55],
        "preferred_styles": ["sharp", "tactical", "dynamic"],
        "summary": "Thrives in sharp, forcing positions with rapid piece activity and direct kingside attacks.",
    },
    "Solid Positional Grinder": {
        "vector": [40, 70, 75, 80, 85, 85],
        "preferred_styles": ["solid", "positional"],
        "summary": "Prefers clean pawn structures, low-risk maneuvering, and squeezing small advantages in endgames.",
    },
    "Opening Theorist": {
        "vector": [60, 95, 70, 75, 65, 75],
        "preferred_styles": ["positional", "dynamic", "tactical"],
        "summary": "Builds strong early positions through deep book knowledge and structured opening preparation.",
    },
    "Endgame Technician": {
        "vector": [45, 60, 80, 75, 95, 80],
        "preferred_styles": ["solid", "positional"],
        "summary": "Excels once queens come off the board, converting subtle imbalances with high precision.",
    },
    "Time-Scramble Improviser": {
        "vector": [80, 50, 35, 60, 60, 45],
        "preferred_styles": ["sharp", "dynamic", "hypermodern"],
        "summary": "Creates chaotic, practical complications but frequently burns clock and risks late-game blunders.",
    },
}

# Explicit side-tagged counters with exact SAN move sequences for one-click board routing
COUNTER_MAP = {
    "Sicilian Defense": [
        {"for_side": "white", "counter": "Sicilian: Alapin Variation (2.c3)", "eco": "B22", "moves": "e4 c5 c3 Nf6 e5 Nd5 d4 cxd4 Nf3", "reason": "Sidesteps heavy Open Sicilian theory and gives White a clean, reliable d4-e4 center."},
        {"for_side": "white", "counter": "Sicilian: Rossolimo Attack (3.Bb5)", "eco": "B30", "moves": "e4 c5 Nf3 Nc6 Bb5 g6 O-O Bg7", "reason": "Puts immediate positional pressure on Black's structure against 2...Nc6."},
    ],
    "French Defense": [
        {"for_side": "white", "counter": "French Defense: Tarrasch Variation (3.Nd2)", "eco": "C03", "moves": "e4 e6 d4 d5 Nd2 Nf6 e5 Nfd7 Bd3 c5 c3", "reason": "Avoids the sharp Winawer pin while keeping strong central flexibility."},
        {"for_side": "white", "counter": "French Defense: Exchange Variation (3.exd5)", "eco": "C01", "moves": "e4 e6 d4 d5 exd5 exd5 Nf3 Nf6 Bd3", "reason": "Eliminates Black's locked-center counterplay and opens clean piece play."},
    ],
    "Caro-Kann Defense": [
        {"for_side": "white", "counter": "Caro-Kann: Advance Variation (3.e5)", "eco": "B12", "moves": "e4 c6 d4 d5 e5 Bf5 Nf3 e6 Be2", "reason": "Seizes space immediately and forces Black to prove counterplay with c5."},
        {"for_side": "white", "counter": "Caro-Kann: Panov-Botvinnik Attack", "eco": "B14", "moves": "e4 c6 d4 d5 exd5 cxd5 c4 Nf6 Nc3 e6 Nf3", "reason": "Creates dynamic open lines against a passive Caro-Kann setup."},
    ],
    "London System": [
        {"for_side": "black", "counter": "Immediate ...c5 & ...Qb6 Counterattack", "eco": "D02", "moves": "d4 d5 Bf4 c5 e3 Nc6 c3 Qb6 Qb3 c4", "reason": "Challenges d4 immediately and targets White's undefended b2 pawn."},
        {"for_side": "black", "counter": "King's Indian Setup vs London", "eco": "A48", "moves": "d4 Nf6 Bf4 g6 Nf3 Bg7 e3 O-O h3 d6", "reason": "Neutralizes the London bishop diagonal and prepares an e5 break."},
    ],
    "Italian Game": [
        {"for_side": "black", "counter": "Two Knights Defense (3...Nf6)", "eco": "C55", "moves": "e4 e5 Nf3 Nc6 Bc4 Nf6 d3 Bc5 c3 d6", "reason": "Takes the initiative against e4 rather than defending passively."},
        {"for_side": "black", "counter": "Petrov's Defense (2...Nf6)", "eco": "C42", "moves": "e4 e5 Nf3 Nf6 Nxe5 d6 Nf3 Nxe4 d4 d5", "reason": "Sidesteps Italian traps completely with rock-solid symmetry."},
    ],
    "Ruy Lopez": [
        {"for_side": "black", "counter": "Ruy Lopez: Berlin Defense (3...Nf6)", "eco": "C65", "moves": "e4 e5 Nf3 Nc6 Bb5 Nf6 O-O Nxe4 d4 Nd6", "reason": "Ultra-solid counterattack on e4 that neutralizes White's attacking plans."},
    ],
    "Queen's Gambit": [
        {"for_side": "black", "counter": "Slav Defense (2...c6)", "eco": "D10", "moves": "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5", "reason": "Supports d5 without locking in the light-squared bishop."},
        {"for_side": "black", "counter": "Nimzo-Indian Defense (3...Bb4)", "eco": "E20", "moves": "d4 Nf6 c4 e6 Nc3 Bb4 e3 O-O Bd3 d5", "reason": "Dynamic control over e4 with flexible pawn structures."},
    ],
    "King's Indian Defense": [
        {"for_side": "white", "counter": "King's Indian: Samisch Variation (5.f3)", "eco": "E80", "moves": "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 f3 O-O Be3", "reason": "Locks down g4 and prepares a powerful kingside assault."},
    ],
    "Scandinavian Defense": [
        {"for_side": "white", "counter": "Main Line Rapid Development (3.Nc3 & d4)", "eco": "B01", "moves": "e4 d5 exd5 Qxd5 Nc3 Qa5 d4 Nf6 Nf3 c6 Bc4", "reason": "Punishes early queen moves by gaining tempos and central space."},
    ],
}

# Explicit White vs Black repertoire catalog for side-specific opening recommendations
WHITE_REPERTOIRE_RECS = [
    {"for_side": "white", "eco": "D02", "name": "London System", "moves": "d4 d5 Bf4 Nf6 e3 c5 c3 Nc6 Nd2 e6 Ngf3", "style": "solid", "why": "Low-theory, reliable pyramid setup with clear middlegame plans against almost any Black setup."},
    {"for_side": "white", "eco": "C53", "name": "Italian Game: Giuoco Piano", "moves": "e4 e5 Nf3 Nc6 Bc4 Bc5 c3 Nf6 d3 d6 O-O", "style": "positional", "why": "Rich strategic maneuvering with safe king and flexible central breaks (d4)."},
    {"for_side": "white", "eco": "C25", "name": "Vienna Game / Gambit", "moves": "e4 e5 Nc3 Nf6 f4 d5 fxe5 Nxe4 Nf3", "style": "sharp", "why": "Aggressive, practical 1.e4 weapon that catches club players off-guard."},
    {"for_side": "white", "eco": "C44", "name": "Scotch Game", "moves": "e4 e5 Nf3 Nc6 d4 exd4 Nxd4 Nf6 Nc3 Bb4", "style": "tactical", "why": "Immediately opens the center for active piece play without memorizing 20 moves of Ruy Lopez."},
    {"for_side": "white", "eco": "D06", "name": "Queen's Gambit", "moves": "d4 d5 c4 e6 Nc3 Nf6 cxd5 exd5 Bg5 Be7 e3", "style": "positional", "why": "Classical central dominance with clean minority-attack or central e4 plans."},
    {"for_side": "white", "eco": "E00", "name": "Catalan Opening", "moves": "d4 Nf6 c4 e6 g3 d5 Bg2 Be7 Nf3 O-O O-O", "style": "positional", "why": "Combines Queen's Gambit structure with relentless Bg2 long-diagonal pressure."},
    {"for_side": "white", "eco": "A10", "name": "English Opening", "moves": "c4 e5 Nc3 Nf6 Nf3 Nc6 g3 d5 cxd5 Nxd5 Bg2", "style": "dynamic", "why": "Flexible flank opening that plays a reversed Sicilian a tempo up."},
    {"for_side": "white", "eco": "B22", "name": "Sicilian: Alapin Variation", "moves": "e4 c5 c3 Nf6 e5 Nd5 d4 cxd4 Nf3 Nc6 cxd4", "style": "solid", "why": "Neutralizes sharp Sicilian theory and fights cleanly for a classical d4-e4 center."},
]

BLACK_REPERTOIRE_RECS = [
    {"for_side": "black", "against": "1.e4", "eco": "B10", "name": "Caro-Kann Defense", "moves": "e4 c6 d4 d5 Nc3 dxe4 Nxe4 Bf5 Ng3 Bg6", "style": "solid", "why": "Rock-solid pawn structure with healthy endgames and an active light-squared bishop."},
    {"for_side": "black", "against": "1.e4", "eco": "B20", "name": "Sicilian: Accelerated Dragon", "moves": "e4 c5 Nf3 Nc6 d4 cxd4 Nxd4 g6 Nc3 Bg7 Be3 Nf6", "style": "dynamic", "why": "Counterattacking setup against 1.e4 with Bg7 pressure and avoids Yugoslav Attack sharp traps."},
    {"for_side": "black", "against": "1.e4", "eco": "C00", "name": "French Defense", "moves": "e4 e6 d4 d5 Nc3 Nf6 e5 Nfd7 f4 c5 Nf3 Nc6", "style": "positional", "why": "Structured counterattacking defense targeting White's d4 pawn base with ...c5."},
    {"for_side": "black", "against": "1.e4", "eco": "C42", "name": "Petrov's Defense", "moves": "e4 e5 Nf3 Nf6 Nxe5 d6 Nf3 Nxe4 d4 d5 Bd3", "style": "solid", "why": "Neutralizes 1.e4 gambits and Italian/Ruy Lopez attacks with clean symmetry."},
    {"for_side": "black", "against": "1.d4", "eco": "D10", "name": "Slav Defense", "moves": "d4 d5 c4 c6 Nf3 Nf6 Nc3 dxc4 a4 Bf5 e3 e6", "style": "solid", "why": "Defends d5 solidly while keeping the c8 bishop free to develop outside the pawn chain."},
    {"for_side": "black", "against": "1.d4", "eco": "E20", "name": "Nimzo-Indian Defense", "moves": "d4 Nf6 c4 e6 Nc3 Bb4 e3 O-O Bd3 d5 Nf3 c5", "style": "positional", "why": "Fights directly for e4 and creates rich positional imbalances against 1.d4."},
    {"for_side": "black", "against": "1.d4", "eco": "E60", "name": "King's Indian Defense", "moves": "d4 Nf6 c4 g6 Nc3 Bg7 e4 d6 Nf3 O-O Be2 e5", "style": "sharp", "why": "Dynamic counterattacking weapon against 1.d4 aiming for a fierce kingside ...f5 attack."},
    {"for_side": "black", "against": "1.d4", "eco": "D30", "name": "Queen's Gambit Declined", "moves": "d4 d5 c4 e6 Nc3 Nf6 Bg5 Be7 e3 O-O Nf3 h6", "style": "solid", "why": "Timeless classical defense with safe king and clear ...c5 or ...e5 breaks."},
]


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
        return datetime.strptime(d[:10], "%Y.%m.%d")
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


def _init_side_bucket() -> Dict[str, Any]:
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


def _finalize_side_bucket(b: Dict[str, Any]) -> Dict[str, Any]:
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
        # Approximate phase accuracy from avg CPL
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


def _find_opening_moves_for_name(eco: str, name: str, fallback_san: List[str]) -> str:
    for item in opening_service.all_openings:
        if item["name"].lower() == (name or "").lower():
            return item["moves"]
    for item in opening_service.all_openings:
        if eco and item["eco"].lower() == eco.lower():
            return item["moves"]
    return " ".join(fallback_san[:10])


def compute_player_insights(
    player_id: int,
    time_class: str = "all",
    include_unknown: bool = False,
    date_range: str = "all",
) -> Dict[str, Any]:
    with get_db() as conn:
        player = conn.execute("SELECT * FROM players WHERE id = ?", (player_id,)).fetchone()
        if not player:
            raise ValueError(f"Player {player_id} not found")
        accounts = [
            dict(r) for r in conn.execute(
                "SELECT id, platform, username, last_synced_at FROM player_accounts WHERE player_id = ?",
                (player_id,),
            ).fetchall()
        ]
        all_games = [
            dict(r) for r in conn.execute(
                '''
                SELECT * FROM games
                WHERE white_player_id = ? OR black_player_id = ?
                ORDER BY date_played ASC, id ASC
                ''',
                (player_id, player_id),
            ).fetchall()
        ]

    if not all_games:
        return {
            "player": dict(player),
            "accounts": accounts,
            "total_games": 0,
            "excluded_unknown_count": 0,
            "time_class_counts": {},
            "message": "No games stored for this player yet. Import PGNs or sync a Chess.com/Lichess account.",
        }

    # Date filter cutoff
    cutoff_dt = None
    if date_range in ("30d", "90d", "365d"):
        days = int(date_range[:-1])
        cutoff_dt = datetime.utcnow() - timedelta(days=days)

    # Classify & count available time formats before filtering
    time_class_counts: Dict[str, int] = defaultdict(int)
    excluded_unknown_count = 0
    filtered_games: List[Dict[str, Any]] = []

    for g in all_games:
        if cutoff_dt:
            gdt = parse_pgn_date(g.get("date_played", ""))
            if gdt and gdt < cutoff_dt:
                continue

        is_white = (g["white_player_id"] == player_id)
        opp_name = g["black_name"] if is_white else g["white_name"]
        unk = is_unknown_or_bot_game(g, opp_name)
        tc = "unknown" if unk else (g.get("time_class") or "unknown").lower()
        time_class_counts[tc] += 1

        if unk and not include_unknown and time_class != "unknown":
            excluded_unknown_count += 1
            continue
        if time_class != "all" and tc != time_class:
            continue
        filtered_games.append(g)

    if not filtered_games:
        return {
            "player": dict(player),
            "accounts": accounts,
            "total_games": 0,
            "excluded_unknown_count": excluded_unknown_count,
            "time_class_counts": dict(time_class_counts),
            "filters": {"time_class": time_class, "include_unknown": include_unknown, "date_range": date_range},
            "message": f"No games match the current filter (time_class='{time_class}', date_range='{date_range}').",
        }

    # Fetch moves only for filtered games
    game_ids = [g["id"] for g in filtered_games]
    moves_by_game: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    with get_db() as conn:
        # Chunk SQL IN clause to avoid SQLite parameter limit (>999)
        for i in range(0, len(game_ids), 500):
            chunk = game_ids[i:i + 500]
            placeholders = ",".join("?" for _ in chunk)
            rows = conn.execute(
                f"SELECT * FROM game_moves WHERE game_id IN ({placeholders}) ORDER BY game_id, ply",
                chunk,
            ).fetchall()
            for r in rows:
                moves_by_game[r["game_id"]].append(dict(r))

    # Accumulators
    sides = {
        "combined": _init_side_bucket(),
        "white": _init_side_bucket(),
        "black": _init_side_bucket(),
    }
    opponents = defaultdict(lambda: {"opponent": "", "games": 0, "wins": 0, "draws": 0, "losses": 0, "as_white_wins": 0, "as_black_wins": 0})
    openings = defaultdict(lambda: {"eco": "", "name": "", "color": "", "games": 0, "wins": 0, "draws": 0, "losses": 0, "accs": [], "sample_san": []})
    rating_history = []

    # Time & Tilt
    phase_times = {"opening": [], "middlegame": [], "endgame": []}
    clock_buckets = {
        "plenty": {"label": ">50% Clock", "moves": 0, "blunders": 0},
        "mid": {"label": "20%–50% Clock", "moves": 0, "blunders": 0},
        "low": {"label": "<20% Clock", "moves": 0, "blunders": 0},
        "scramble": {"label": "<30s Scramble", "moves": 0, "blunders": 0},
    }
    rush_errors = 0
    prev_outcome = None
    after_win = {"games": 0, "wins": 0}
    after_loss = {"games": 0, "wins": 0}

    # Clickable evidence lists
    blown_wins_list: List[Dict[str, Any]] = []
    worst_blunders_list: List[Dict[str, Any]] = []
    time_collapse_list: List[Dict[str, Any]] = []

    book_depths = []
    endgame_scores = []
    short_decisive_games = 0
    game_feature_rows = []

    for g in filtered_games:
        is_white = (g["white_player_id"] == player_id)
        color = "white" if is_white else "black"
        res = g["result"]
        if (is_white and res == "1-0") or (not is_white and res == "0-1"):
            outcome = "win"
        elif res == "1/2-1/2":
            outcome = "draw"
        elif res in ("1-0", "0-1"):
            outcome = "loss"
        else:
            outcome = "unknown"

        # Tilt tracking
        if prev_outcome == "win" and outcome in ("win", "draw", "loss"):
            after_win["games"] += 1
            if outcome == "win":
                after_win["wins"] += 1
        elif prev_outcome == "loss" and outcome in ("win", "draw", "loss"):
            after_loss["games"] += 1
            if outcome == "win":
                after_loss["wins"] += 1
        if outcome in ("win", "draw", "loss"):
            prev_outcome = outcome

        opp_name = g["black_name"] if is_white else g["white_name"]
        opp_key = opp_name.lower()
        opponents[opp_key]["opponent"] = opp_name
        opponents[opp_key]["games"] += 1
        if outcome in ("win", "draw", "loss"):
            opponents[opp_key][f"{outcome}s" if outcome != "loss" else "losses"] += 1
            if outcome == "win":
                opponents[opp_key]["as_white_wins" if is_white else "as_black_wins"] += 1

        elo = g["white_elo"] if is_white else g["black_elo"]
        if elo:
            rating_history.append({
                "date": g["date_played"],
                "elo": elo,
                "time_class": g["time_class"],
                "result": outcome,
            })

        acc = g["white_accuracy"] if is_white else g["black_accuracy"]
        acpl = g["white_acpl"] if is_white else g["black_acpl"]
        g_blunders = (g["blunders_white"] if is_white else g["blunders_black"]) or 0
        g_mistakes = (g["mistakes_white"] if is_white else g["mistakes_black"]) or 0
        g_inacc = (g["inaccuracies_white"] if is_white else g["inaccuracies_black"]) or 0

        for skey in ("combined", color):
            sb = sides[skey]
            sb["games"] += 1
            if outcome in ("win", "draw", "loss"):
                sb[f"{outcome}s" if outcome != "loss" else "losses"] += 1
            if g["analyzed"]:
                sb["analyzed_games"] += 1
                if acc is not None:
                    sb["accs"].append(acc)
                if acpl is not None:
                    sb["acpls"].append(acpl)
                sb["blunders"] += g_blunders
                sb["mistakes"] += g_mistakes
                sb["inaccuracies"] += g_inacc

        book_depths.append(g["book_plies"] or 0)
        if g["total_plies"] and g["total_plies"] <= 50 and outcome in ("win", "loss"):
            short_decisive_games += 1
        if g["total_plies"] and g["total_plies"] >= 70 and outcome in ("win", "draw", "loss"):
            endgame_scores.append(1.0 if outcome == "win" else (0.5 if outcome == "draw" else 0.0))

        gmoves = moves_by_game.get(g["id"], [])
        op_name = g["opening_name"] or "Unknown Opening"
        op_eco = g["eco"] or "?"
        op_key = (op_eco, op_name, color)
        openings[op_key]["eco"] = op_eco
        openings[op_key]["name"] = op_name
        openings[op_key]["color"] = color
        openings[op_key]["games"] += 1
        if outcome in ("win", "draw", "loss"):
            openings[op_key][f"{outcome}s" if outcome != "loss" else "losses"] += 1
        if acc is not None:
            openings[op_key]["accs"].append(acc)
        if not openings[op_key]["sample_san"] and gmoves:
            openings[op_key]["sample_san"] = [m["san"] for m in gmoves[:10]]

        # Move-level deep diagnostics
        base_sec = parse_base_seconds(g.get("time_control", ""))
        max_player_eval = -99999
        min_player_eval = 99999
        first_blunder_move = None
        worst_mv = None
        worst_low_clk_mv = None
        g_avg_time = []

        for mv in gmoves:
            ply = mv["ply"]
            mv_is_white = (ply % 2 == 1)
            move_num = (ply + 1) // 2

            ev = mv.get("eval_cp")
            if ev is not None and g["analyzed"]:
                pov_ev = ev if is_white else -ev
                if pov_ev > max_player_eval:
                    max_player_eval = pov_ev
                if pov_ev < min_player_eval:
                    min_player_eval = pov_ev

            if mv_is_white != is_white:
                continue

            t_spent = mv.get("time_spent_sec")
            clk = mv.get("clock_sec")
            cp_loss = mv.get("cp_loss")
            cls = mv.get("classification", "")

            if t_spent is not None and t_spent < 600:
                g_avg_time.append(t_spent)
                if move_num <= 10:
                    phase_times["opening"].append(t_spent)
                elif move_num <= 25:
                    phase_times["middlegame"].append(t_spent)
                else:
                    phase_times["endgame"].append(t_spent)
                if cp_loss is not None and t_spent <= 2.0 and cp_loss >= 150:
                    rush_errors += 1

            if g["analyzed"] and cp_loss is not None:
                if move_num <= 10:
                    pkey = "opening"
                elif move_num <= 15:
                    pkey = "transition"
                elif move_num <= 25:
                    pkey = "middlegame"
                else:
                    pkey = "endgame"

                for skey in ("combined", color):
                    pb = sides[skey]["phases"][pkey]
                    pb["moves"] += 1
                    pb["cpls"].append(min(cp_loss, 600))
                    if cls == "blunder":
                        pb["blunders"] += 1

                if cls == "blunder":
                    if first_blunder_move is None:
                        first_blunder_move = move_num
                    if worst_mv is None or cp_loss > worst_mv["cp_loss"]:
                        worst_mv = {
                            "game_id": g["id"],
                            "ply": ply,
                            "move_num": move_num,
                            "san": mv["san"],
                            "best_move_san": mv.get("best_move_san") or "",
                            "cp_loss": cp_loss,
                            "opponent": opp_name,
                            "color": color,
                            "result": outcome,
                            "date": g["date_played"],
                            "opening": f"{op_eco} {op_name}".strip(),
                        }

            if clk is not None and g["analyzed"]:
                if clk < 30.0:
                    bkey = "scramble"
                elif base_sec and base_sec > 0:
                    ratio = clk / base_sec
                    bkey = "plenty" if ratio > 0.5 else ("mid" if ratio >= 0.2 else "low")
                else:
                    bkey = "low" if clk < 60.0 else "mid"
                clock_buckets[bkey]["moves"] += 1
                if cls == "blunder":
                    clock_buckets[bkey]["blunders"] += 1
                    if bkey in ("low", "scramble") and (worst_low_clk_mv is None or (cp_loss or 0) > worst_low_clk_mv["cp_loss"]):
                        worst_low_clk_mv = {
                            "game_id": g["id"],
                            "ply": ply,
                            "move_num": move_num,
                            "san": mv["san"],
                            "best_move_san": mv.get("best_move_san") or "",
                            "cp_loss": cp_loss or 0,
                            "clock_sec": round(clk, 1),
                            "opponent": opp_name,
                            "color": color,
                            "result": outcome,
                            "date": g["date_played"],
                        }

        if first_blunder_move is not None:
            for skey in ("combined", color):
                sides[skey]["first_blunder_moves"].append(first_blunder_move)

        if worst_mv:
            worst_blunders_list.append(worst_mv)
        if worst_low_clk_mv:
            time_collapse_list.append(worst_low_clk_mv)

        # Advantage capitalization (+300cp) & Resourcefulness (-300cp)
        if g["analyzed"] and outcome in ("win", "draw", "loss"):
            if max_player_eval >= 300:
                for skey in ("combined", color):
                    sides[skey]["reached_winning"] += 1
                    if outcome == "win":
                        sides[skey]["converted_winning"] += 1
                    else:
                        sides[skey]["blown_winning"] += 1
                if outcome != "win" and worst_mv:
                    blown_wins_list.append(worst_mv)
            if min_player_eval <= -300:
                for skey in ("combined", color):
                    sides[skey]["reached_losing"] += 1
                    if outcome in ("win", "draw"):
                        sides[skey]["saved_losing"] += 1

        game_feature_rows.append([
            float(g["total_plies"] or 40),
            float(acc if acc is not None else 70.0),
            float(g_blunders),
            float(g["book_plies"] or 4),
            float(np.mean(g_avg_time)) if g_avg_time else 8.0,
            1.0 if outcome == "win" else (0.5 if outcome == "draw" else 0.0),
        ])

    # Finalize side summaries
    summary_combined = _finalize_side_bucket(sides["combined"])
    summary_white = _finalize_side_bucket(sides["white"])
    summary_black = _finalize_side_bucket(sides["black"])

    # Clock bucket rates
    clock_chart = []
    for k in ("plenty", "mid", "low", "scramble"):
        cb = clock_buckets[k]
        rate = round(100.0 * cb["blunders"] / cb["moves"], 2) if cb["moves"] >= 5 else None
        clock_chart.append({
            "bucket": k,
            "label": cb["label"],
            "moves": cb["moves"],
            "blunders": cb["blunders"],
            "blunder_rate_pct": rate,
        })

    plenty_rate = clock_chart[0]["blunder_rate_pct"]
    scramble_rate = clock_chart[3]["blunder_rate_pct"] or clock_chart[2]["blunder_rate_pct"]
    blunder_mult = round(scramble_rate / max(plenty_rate, 0.2), 2) if (plenty_rate is not None and scramble_rate is not None) else None

    # Playstyle Archetype (ML cosine similarity)
    total = len(filtered_games)
    win_rate = summary_combined["win_rate_pct"]
    aggression = round(min(100.0, max(20.0, 35.0 + 90.0 * (short_decisive_games / total))), 1)
    opening_prep = round(min(100.0, max(15.0, (np.mean(book_depths) / 14.0) * 100.0)), 1)
    time_discipline = round(min(100.0, max(20.0, 85.0 - min(40.0, rush_errors * 1.5) - ((blunder_mult or 1.0) - 1.0) * 12.0)), 1)
    tactical_acc = summary_combined["avg_accuracy"] if summary_combined["avg_accuracy"] is not None else round(45.0 + win_rate * 0.4, 1)
    endgame_res = round(float(np.mean(endgame_scores)) * 100.0, 1) if endgame_scores else win_rate
    consistency = round(max(20.0, 100.0 - float(np.std(sides["combined"]["accs"])) * 2.5), 1) if len(sides["combined"]["accs"]) >= 3 else 65.0

    player_vec = np.array([[aggression, opening_prep, time_discipline, tactical_acc, endgame_res, consistency]])
    best_arch = "Solid Positional Grinder"
    best_sim = -1.0
    for name, info in ARCHETYPES.items():
        sim = float(cosine_similarity(player_vec, np.array([info["vector"]]))[0][0])
        if sim > best_sim:
            best_sim = sim
            best_arch = name

    # Openings split by White & Black, with playable moves for one-click board routing
    white_openings = []
    black_openings = []
    played_white_ecos = set()
    played_black_ecos = set()
    for _, op in openings.items():
        g_cnt = op["games"]
        score = op["wins"] + 0.5 * op["draws"]
        entry = {
            "eco": op["eco"],
            "name": op["name"],
            "color": op["color"],
            "games": g_cnt,
            "wins": op["wins"],
            "draws": op["draws"],
            "losses": op["losses"],
            "score_pct": round(100.0 * score / g_cnt, 1),
            "wilson_score": wilson_lower_bound(score, g_cnt),
            "avg_accuracy": round(float(np.mean(op["accs"])), 1) if op["accs"] else None,
            "low_sample": g_cnt < 10,
            "moves": _find_opening_moves_for_name(op["eco"], op["name"], op["sample_san"]),
        }
        if op["color"] == "white":
            played_white_ecos.add(op["eco"])
            white_openings.append(entry)
        else:
            played_black_ecos.add(op["eco"])
            black_openings.append(entry)

    white_openings.sort(key=lambda x: (-x["games"], -x["score_pct"]))
    black_openings.sort(key=lambda x: (-x["games"], -x["score_pct"]))
    all_openings_sorted = sorted(white_openings + black_openings, key=lambda x: (-x["games"], -x["score_pct"]))

    # Side-tagged counter recommendations for struggling openings (<48% score, >=3 games)
    counter_recs = []
    for op in all_openings_sorted:
        if op["games"] >= 3 and op["score_pct"] < 48.0:
            matched = []
            for key, counters in COUNTER_MAP.items():
                if key.lower() in op["name"].lower():
                    # Match counters relevant to the player's side (or all if generic)
                    side_matched = [c for c in counters if c.get("for_side") == op["color"]]
                    matched = side_matched or counters
                    break
            counter_recs.append({
                "for_side": op["color"],
                "struggling_opening": op["name"],
                "eco": op["eco"],
                "games": op["games"],
                "score_pct": op["score_pct"],
                "low_sample": op["low_sample"],
                "moves": op["moves"],
                "suggested_counters": matched or [{
                    "for_side": op["color"],
                    "counter": f"Drill main line of {op['name']} as {op['color'].title()}",
                    "eco": op["eco"],
                    "moves": op["moves"],
                    "reason": "Open this line on the Analysis Board with Stockfish arrows to find your earliest deviation.",
                }],
            })

    # Side-specific New Opening Recommendations (Explicitly separated For White & For Black)
    pref_styles = set(ARCHETYPES[best_arch]["preferred_styles"])
    rec_white = [r for r in WHITE_REPERTOIRE_RECS if r["eco"] not in played_white_ecos]
    rec_white.sort(key=lambda r: (0 if r["style"] in pref_styles else 1))
    rec_black = [r for r in BLACK_REPERTOIRE_RECS if r["eco"] not in played_black_ecos]
    rec_black.sort(key=lambda r: (0 if r["style"] in pref_styles else 1))

    # Actionable "Going Right" vs "Needs Work" Report
    going_right: List[Dict[str, Any]] = []
    needs_work: List[Dict[str, Any]] = []

    # 1. Color gap check
    if summary_white["games"] >= 5 and summary_black["games"] >= 5:
        if summary_white["score_pct"] >= 55:
            going_right.append({
                "title": f"Strong White Results ({summary_white['score_pct']}%)",
                "detail": f"You score {summary_white['score_pct']}% across {summary_white['games']} White games"
                          + (f" with {summary_white['avg_accuracy']}% avg accuracy." if summary_white["avg_accuracy"] else "."),
            })
        if summary_black["score_pct"] >= 52:
            going_right.append({
                "title": f"Resilient Black Repertoire ({summary_black['score_pct']}%)",
                "detail": f"You score {summary_black['score_pct']}% across {summary_black['games']} Black games.",
            })
        elif summary_black["score_pct"] < 44:
            needs_work.append({
                "title": f"Black Score Lagging ({summary_black['score_pct']}%)",
                "detail": f"Your Black score trails your White score ({summary_white['score_pct']}%) by {round(summary_white['score_pct'] - summary_black['score_pct'], 1)} points. Focus on solid Black defenses.",
            })

    # 2. Phase strengths & weaknesses
    valid_phases = [p for p in summary_combined["phases"] if p["avg_cpl"] is not None and p["moves"] >= 20]
    if valid_phases:
        best_p = min(valid_phases, key=lambda p: p["avg_cpl"])
        worst_p = max(valid_phases, key=lambda p: p["avg_cpl"])
        going_right.append({
            "title": f"Strongest Phase: {best_p['label']}",
            "detail": f"Only {best_p['avg_cpl']} avg centipawn loss ({best_p['accuracy_est']}% est. accuracy) across {best_p['moves']} moves.",
        })
        if worst_p["avg_cpl"] >= 55:
            needs_work.append({
                "title": f"Biggest Leak Phase: {worst_p['label']}",
                "detail": f"{worst_p['avg_cpl']} avg centipawn loss and {worst_p['blunders_per_100']}% blunder rate — this is where you lose the most rating.",
            })

    # 3. Advantage capitalization & resourcefulness
    adv = summary_combined["advantage_capitalization"]
    if adv["reached_winning"] >= 3:
        if adv["conversion_pct"] >= 82:
            going_right.append({
                "title": f"Clinical Conversion ({adv['conversion_pct']}%)",
                "detail": f"You converted {adv['converted_wins']} of {adv['reached_winning']} winning (+3.0) positions into wins.",
            })
        elif adv["blown_wins"] >= 2:
            needs_work.append({
                "title": f"Blown Winning Positions ({adv['blown_wins']} of {adv['reached_winning']})",
                "detail": f"You reached +3.0 or better in {adv['reached_winning']} games but only converted {adv['conversion_pct']}%. Review these games below to tighten technique.",
            })

    res_stat = summary_combined["resourcefulness"]
    if res_stat["reached_losing"] >= 5 and res_stat["save_pct"] >= 20:
        going_right.append({
            "title": f"Resourceful Defender ({res_stat['save_pct']}% saved)",
            "detail": f"You salvaged {res_stat['saved_games']} of {res_stat['reached_losing']} games after falling behind by -3.0 or worse.",
        })

    # 4. Time trouble & Tilt
    if blunder_mult and blunder_mult >= 1.8:
        needs_work.append({
            "title": f"Time-Trouble Blunders ({blunder_mult}x spike)",
            "detail": f"Your blunder rate jumps {blunder_mult}x when low on clock compared to >50% time remaining.",
        })

    win_after_loss = round(100.0 * after_loss["wins"] / after_loss["games"], 1) if after_loss["games"] >= 5 else None
    win_after_win = round(100.0 * after_win["wins"] / after_win["games"], 1) if after_win["games"] >= 5 else None
    if win_after_loss is not None and win_after_win is not None and (win_after_win - win_after_loss) >= 10.0:
        needs_work.append({
            "title": f"Post-Loss Tilt Detected ({win_after_loss}% vs {win_after_win}%)",
            "detail": f"Your win rate drops from {win_after_win}% after a win to {win_after_loss}% right after a loss. Take a 5-minute break after tough losses.",
        })

    # 5. Best/Worst High-Sample Opening
    reliable_ops = [o for o in all_openings_sorted if o["games"] >= 5]
    if reliable_ops:
        top_op = max(reliable_ops, key=lambda o: o["score_pct"])
        if top_op["score_pct"] >= 58:
            going_right.append({
                "title": f"Top Weapon: {top_op['eco']} {top_op['name']} ({top_op['color'].title()})",
                "detail": f"{top_op['score_pct']}% score across {top_op['games']} games.",
            })
        bad_op = min(reliable_ops, key=lambda o: o["score_pct"])
        if bad_op["score_pct"] <= 42:
            needs_work.append({
                "title": f"Opening Leak: {bad_op['eco']} {bad_op['name']} ({bad_op['color'].title()})",
                "detail": f"Only {bad_op['score_pct']}% across {bad_op['games']} games — check the Openings tab for concrete counters.",
            })

    # Sort clickable evidence lists
    blown_wins_list.sort(key=lambda x: -x["cp_loss"])
    worst_blunders_list.sort(key=lambda x: -x["cp_loss"])
    time_collapse_list.sort(key=lambda x: -x["cp_loss"])

    opp_list = []
    for _, o in opponents.items():
        g_cnt = o["games"]
        score = o["wins"] + 0.5 * o["draws"]
        opp_list.append({**o, "score_pct": round(100.0 * score / g_cnt, 1)})
    opp_list.sort(key=lambda x: (-x["games"], -x["score_pct"]))

    return {
        "player": dict(player),
        "accounts": accounts,
        "filters": {"time_class": time_class, "include_unknown": include_unknown, "date_range": date_range},
        "time_class_counts": dict(time_class_counts),
        "excluded_unknown_count": excluded_unknown_count,
        "total_games": total,
        "analyzed_games": summary_combined["analyzed_games"],
        "sides": {
            "combined": summary_combined,
            "white": summary_white,
            "black": summary_black,
        },
        "action_report": {
            "going_right": going_right,
            "needs_work": needs_work,
            "blown_wins": blown_wins_list[:10],
            "worst_blunders": worst_blunders_list[:10],
        },
        "playstyle": {
            "archetype": best_arch,
            "summary": ARCHETYPES[best_arch]["summary"],
            "radar": [
                {"metric": "Aggression", "value": aggression},
                {"metric": "Opening Prep", "value": opening_prep},
                {"metric": "Time Discipline", "value": time_discipline},
                {"metric": "Tactical Accuracy", "value": tactical_acc},
                {"metric": "Endgame", "value": endgame_res},
                {"metric": "Consistency", "value": consistency},
            ],
        },
        "rating_history": rating_history[-150:],
        "time_management": {
            "games_with_clocks": sum(1 for g in filtered_games if g["has_clock_data"]),
            "avg_sec_opening": round(float(np.mean(phase_times["opening"])), 1) if phase_times["opening"] else None,
            "avg_sec_middlegame": round(float(np.mean(phase_times["middlegame"])), 1) if phase_times["middlegame"] else None,
            "avg_sec_endgame": round(float(np.mean(phase_times["endgame"])), 1) if phase_times["endgame"] else None,
            "clock_buckets": clock_chart,
            "time_trouble_blunder_multiplier": blunder_mult,
            "rush_errors_under_2s": rush_errors,
            "tilt": {
                "win_rate_after_win": win_after_win,
                "games_after_win": after_win["games"],
                "win_rate_after_loss": win_after_loss,
                "games_after_loss": after_loss["games"],
            },
            "time_collapses": time_collapse_list[:8],
        },
        "openings": {
            "white": white_openings[:30],
            "black": black_openings[:30],
            "combined": all_openings_sorted[:40],
        },
        "opponents": opp_list[:40],
        "recommendations": {
            "counters_to_leaks": counter_recs[:8],
            "new_openings_white": rec_white[:4],
            "new_openings_black": rec_black[:4],
        },
    }
