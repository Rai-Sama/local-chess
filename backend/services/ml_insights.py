import math
from collections import defaultdict
from typing import Any, Dict, List, Optional
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.preprocessing import StandardScaler
from database import get_db
from services.opening_service import opening_service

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

COUNTER_MAP = {
    "Sicilian Defense": [
        {"counter": "Sicilian: Alapin Variation (2.c3)", "eco": "B22", "reason": "Sidesteps heavy Open Sicilian theory and gives White a clean, reliable d4-e4 center."},
        {"counter": "Sicilian: Rossolimo Attack (3.Bb5)", "eco": "B30", "reason": "Puts immediate positional pressure on Black's structure against 2...Nc6."},
    ],
    "French Defense": [
        {"counter": "French Defense: Tarrasch Variation (3.Nd2)", "eco": "C03", "reason": "Avoids the sharp Winawer pin while keeping strong central flexibility."},
        {"counter": "French Defense: Exchange Variation (3.exd5)", "eco": "C01", "reason": "Eliminates Black's locked-center counterplay and opens clean piece play."},
    ],
    "Caro-Kann Defense": [
        {"counter": "Caro-Kann: Advance Variation (3.e5)", "eco": "B12", "reason": "Seizes space immediately and forces Black to prove counterplay with c5."},
        {"counter": "Caro-Kann: Panov-Botvinnik Attack", "eco": "B14", "reason": "Creates dynamic open lines against a passive Caro-Kann setup."},
    ],
    "London System": [
        {"counter": "Immediate ...c5 & ...Qb6 Counterattack", "eco": "D02", "reason": "Challenges d4 and targets the undefended b2 pawn early."},
        {"counter": "King's Indian Setup (...Nf6, ...g6, ...Bg7, ...d6, ...O-O)", "eco": "A48", "reason": "Neutralizes the London bishop diagonal and prepares an e5 break."},
    ],
    "Italian Game": [
        {"counter": "Two Knights Defense (3...Nf6)", "eco": "C55", "reason": "Takes the initiative against e4 rather than defending passively."},
        {"counter": "Petrov's Defense (2...Nf6)", "eco": "C42", "reason": "Sidesteps Italian traps completely with rock-solid symmetry."},
    ],
    "Ruy Lopez": [
        {"counter": "Ruy Lopez: Berlin Defense (3...Nf6)", "eco": "C65", "reason": "Ultra-solid counterattack on e4 that neutralizes White's attacking plans."},
    ],
    "Queen's Gambit": [
        {"counter": "Slav Defense (2...c6)", "eco": "D10", "reason": "Supports d5 without locking in the light-squared bishop."},
        {"counter": "Nimzo-Indian Defense (1.d4 Nf6 2.c4 e6 3.Nc3 Bb4)", "eco": "E20", "reason": "Dynamic control over e4 with flexible pawn structures."},
    ],
    "King's Indian Defense": [
        {"counter": "King's Indian: Samisch Variation (5.f3)", "eco": "E80", "reason": "Locks down g4 and prepares a powerful kingside assault."},
    ],
    "Scandinavian Defense": [
        {"counter": "Main Line with 3.Nc3 & Rapid Development (d4, Nf3, Bc4/Bd2)", "eco": "B01", "reason": "Punishes early queen moves by gaining tempos and central space."},
    ],
}


def wilson_lower_bound(wins: float, total: int, z: float = 1.28) -> float:
    if total == 0:
        return 0.0
    p = wins / total
    denom = 1 + z * z / total
    centre = p + z * z / (2 * total)
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total)
    return round(100.0 * (centre - margin) / denom, 1)


def compute_player_insights(player_id: int) -> Dict[str, Any]:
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
        games = [
            dict(r) for r in conn.execute(
                '''
                SELECT * FROM games
                WHERE white_player_id = ? OR black_player_id = ?
                ORDER BY date_played ASC, id ASC
                ''',
                (player_id, player_id),
            ).fetchall()
        ]
        game_ids = [g["id"] for g in games]
        moves_by_game: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
        if game_ids:
            placeholders = ",".join("?" for _ in game_ids)
            rows = conn.execute(
                f"SELECT * FROM game_moves WHERE game_id IN ({placeholders}) ORDER BY game_id, ply",
                game_ids,
            ).fetchall()
            for r in rows:
                moves_by_game[r["game_id"]].append(dict(r))

    if not games:
        return {
            "player": dict(player),
            "accounts": accounts,
            "total_games": 0,
            "message": "No games stored for this player yet. Import PGNs or sync a Chess.com/Lichess account.",
        }

    # Aggregate stats
    wins = draws = losses = 0
    white_stats = {"games": 0, "wins": 0, "draws": 0, "losses": 0}
    black_stats = {"games": 0, "wins": 0, "draws": 0, "losses": 0}
    by_time_class = defaultdict(lambda: {"games": 0, "wins": 0, "draws": 0, "losses": 0})
    opponents = defaultdict(lambda: {"opponent": "", "games": 0, "wins": 0, "draws": 0, "losses": 0})
    openings = defaultdict(lambda: {"eco": "", "name": "", "color": "", "games": 0, "wins": 0, "draws": 0, "losses": 0, "accs": []})
    rating_history = []

    # Time & ML feature accumulators
    phase_times = {"opening": [], "middlegame": [], "endgame": []}
    low_clock_blunders = 0
    low_clock_moves = 0
    normal_clock_blunders = 0
    normal_clock_moves = 0
    rush_errors = 0
    clock_cp_pairs = []

    accs_all = []
    acpls_all = []
    book_depths = []
    endgame_scores = []
    short_decisive_games = 0
    game_feature_rows = []
    game_feature_meta = []

    for g in games:
        is_white = (g["white_player_id"] == player_id)
        color = "white" if is_white else "black"
        res = g["result"]
        if (is_white and res == "1-0") or (not is_white and res == "0-1"):
            outcome = "win"
            wins += 1
        elif res == "1/2-1/2":
            outcome = "draw"
            draws += 1
        elif res in ("1-0", "0-1"):
            outcome = "loss"
            losses += 1
        else:
            outcome = "unknown"

        c_bucket = white_stats if is_white else black_stats
        c_bucket["games"] += 1
        if outcome in ("win", "draw", "loss"):
            c_bucket[f"{outcome}s" if outcome != "loss" else "losses"] += 1

        tc = g["time_class"] or "unknown"
        by_time_class[tc]["games"] += 1
        if outcome in ("win", "draw", "loss"):
            by_time_class[tc][f"{outcome}s" if outcome != "loss" else "losses"] += 1

        opp_name = g["black_name"] if is_white else g["white_name"]
        opp_key = opp_name.lower()
        opponents[opp_key]["opponent"] = opp_name
        opponents[opp_key]["games"] += 1
        if outcome in ("win", "draw", "loss"):
            opponents[opp_key][f"{outcome}s" if outcome != "loss" else "losses"] += 1

        elo = g["white_elo"] if is_white else g["black_elo"]
        if elo:
            rating_history.append({
                "date": g["date_played"],
                "elo": elo,
                "time_class": tc,
                "result": outcome,
            })

        acc = g["white_accuracy"] if is_white else g["black_accuracy"]
        acpl = g["white_acpl"] if is_white else g["black_acpl"]
        if acc is not None:
            accs_all.append(acc)
        if acpl is not None:
            acpls_all.append(acpl)
        book_depths.append(g["book_plies"] or 0)

        if g["total_plies"] and g["total_plies"] <= 50 and outcome in ("win", "loss"):
            short_decisive_games += 1
        if g["total_plies"] and g["total_plies"] >= 70 and outcome in ("win", "draw", "loss"):
            endgame_scores.append(1.0 if outcome == "win" else (0.5 if outcome == "draw" else 0.0))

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

        # Per-move time & blunder analysis
        gmoves = moves_by_game.get(g["id"], [])
        g_avg_time = []
        g_blunders = (g["blunders_white"] if is_white else g["blunders_black"]) or 0
        for mv in gmoves:
            mv_is_white = (mv["ply"] % 2 == 1)
            if mv_is_white != is_white:
                continue
            t_spent = mv.get("time_spent_sec")
            clk = mv.get("clock_sec")
            cp_loss = mv.get("cp_loss")
            cls = mv.get("classification", "")

            if t_spent is not None and t_spent < 600:
                g_avg_time.append(t_spent)
                if mv["ply"] <= 16:
                    phase_times["opening"].append(t_spent)
                elif mv["ply"] <= 50:
                    phase_times["middlegame"].append(t_spent)
                else:
                    phase_times["endgame"].append(t_spent)

                if cp_loss is not None:
                    clock_cp_pairs.append((t_spent, min(cp_loss, 600)))
                    if t_spent <= 2.0 and cp_loss >= 150:
                        rush_errors += 1

            if clk is not None and g["analyzed"]:
                if clk < 60.0:
                    low_clock_moves += 1
                    if cls == "blunder":
                        low_clock_blunders += 1
                else:
                    normal_clock_moves += 1
                    if cls == "blunder":
                        normal_clock_blunders += 1

        game_feature_rows.append([
            float(g["total_plies"] or 40),
            float(acc if acc is not None else 70.0),
            float(g_blunders),
            float(g["book_plies"] or 4),
            float(np.mean(g_avg_time)) if g_avg_time else 8.0,
            1.0 if outcome == "win" else (0.5 if outcome == "draw" else 0.0),
        ])
        game_feature_meta.append({"id": g["id"], "opening": op_name, "result": outcome, "plies": g["total_plies"]})

    total = len(games)
    win_rate = round(100.0 * wins / total, 1)

    # Playstyle Radar (6 normalized 0-100 scores)
    aggression = round(min(100.0, max(20.0, 35.0 + 90.0 * (short_decisive_games / total))), 1)
    opening_prep = round(min(100.0, max(15.0, (np.mean(book_depths) / 14.0) * 100.0)), 1)
    low_rate = (low_clock_blunders / low_clock_moves) if low_clock_moves >= 5 else 0.05
    norm_rate = (normal_clock_blunders / normal_clock_moves) if normal_clock_moves >= 5 else 0.04
    blunder_mult = round(low_rate / max(norm_rate, 0.01), 2) if (low_clock_moves >= 5 and normal_clock_moves >= 5) else None
    time_discipline = round(min(100.0, max(20.0, 85.0 - (rush_errors * 2.5) - ((blunder_mult or 1.0) - 1.0) * 15.0)), 1)
    tactical_acc = round(float(np.mean(accs_all)), 1) if accs_all else round(45.0 + win_rate * 0.4, 1)
    endgame_res = round(float(np.mean(endgame_scores)) * 100.0, 1) if endgame_scores else round(win_rate, 1)
    consistency = round(max(20.0, 100.0 - float(np.std(accs_all)) * 2.5), 1) if len(accs_all) >= 3 else 65.0

    player_vec = np.array([[aggression, opening_prep, time_discipline, tactical_acc, endgame_res, consistency]])
    best_arch = "Solid Positional Grinder"
    best_sim = -1.0
    arch_scores = {}
    for name, info in ARCHETYPES.items():
        sim = float(cosine_similarity(player_vec, np.array([info["vector"]]))[0][0])
        arch_scores[name] = round(sim * 100.0, 1)
        if sim > best_sim:
            best_sim = sim
            best_arch = name

    # KMeans Game Clustering (ML) when >= 6 games exist
    game_clusters = []
    if len(game_feature_rows) >= 6:
        X = StandardScaler().fit_transform(np.array(game_feature_rows))
        k = min(3, len(game_feature_rows) // 2)
        km = KMeans(n_clusters=k, n_init=10, random_state=42)
        labels = km.fit_predict(X)
        for cid in range(k):
            idxs = [i for i, lb in enumerate(labels) if lb == cid]
            sub = [game_feature_rows[i] for i in idxs]
            avg_plies = round(float(np.mean([r[0] for r in sub])), 1)
            avg_acc = round(float(np.mean([r[1] for r in sub])), 1)
            avg_bl = round(float(np.mean([r[2] for r in sub])), 1)
            avg_score = round(float(np.mean([r[5] for r in sub])) * 100.0, 1)
            if avg_score >= 65 and avg_bl <= 1.5:
                tag = "Clean & Controlled Wins"
            elif avg_bl >= 2.5:
                tag = "High-Blunder / Chaotic Games"
            elif avg_plies >= 75:
                tag = "Long Endgame Battles"
            else:
                tag = f"Standard Games (Cluster {cid + 1})"
            game_clusters.append({
                "cluster": tag,
                "game_count": len(idxs),
                "win_score_pct": avg_score,
                "avg_accuracy": avg_acc,
                "avg_blunders": avg_bl,
                "avg_plies": avg_plies,
            })

    # Openings table
    opening_list = []
    played_ecos = set()
    for _, op in openings.items():
        played_ecos.add(op["eco"])
        g_cnt = op["games"]
        score = op["wins"] + 0.5 * op["draws"]
        opening_list.append({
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
        })
    opening_list.sort(key=lambda x: (-x["games"], -x["score_pct"]))

    # Opponent head-to-head
    opp_list = []
    for _, o in opponents.items():
        g_cnt = o["games"]
        score = o["wins"] + 0.5 * o["draws"]
        opp_list.append({
            **o,
            "score_pct": round(100.0 * score / g_cnt, 1),
        })
    opp_list.sort(key=lambda x: (-x["games"], -x["score_pct"]))

    # Counter recommendations for weak openings (<45% score, >=2 games)
    counter_recs = []
    for op in opening_list:
        if op["games"] >= 2 and op["score_pct"] < 48.0:
            matched_counters = []
            for key, counters in COUNTER_MAP.items():
                if key.lower() in op["name"].lower():
                    matched_counters = counters
                    break
            counter_recs.append({
                "struggling_opening": op["name"],
                "eco": op["eco"],
                "color": op["color"],
                "games": op["games"],
                "score_pct": op["score_pct"],
                "suggested_counters": matched_counters or [
                    {"counter": "Review first deviation from book in Opening Explorer", "eco": op["eco"], "reason": "Identify where you leave theory early and drill the main-line plan."}
                ],
            })

    # Recommend new openings matching playstyle archetype
    preferred_styles = ARCHETYPES[best_arch]["preferred_styles"]
    new_opening_recs = []
    for item in opening_service.all_openings:
        if item["eco"] not in played_ecos and item.get("style") in preferred_styles:
            new_opening_recs.append({
                "eco": item["eco"],
                "name": item["name"],
                "moves": item["moves"],
                "style": item["style"],
                "why": f"Matches your '{best_arch}' profile: {item['ideas']}",
            })
        if len(new_opening_recs) >= 6:
            break

    # Time management correlation
    time_cp_corr = None
    if len(clock_cp_pairs) >= 15:
        ts = np.array([p[0] for p in clock_cp_pairs])
        cps = np.array([p[1] for p in clock_cp_pairs])
        if np.std(ts) > 0 and np.std(cps) > 0:
            time_cp_corr = round(float(np.corrcoef(ts, cps)[0, 1]), 3)

    return {
        "player": dict(player),
        "accounts": accounts,
        "total_games": total,
        "analyzed_games": sum(1 for g in games if g["analyzed"]),
        "record": {"wins": wins, "draws": draws, "losses": losses, "win_rate_pct": win_rate},
        "by_color": {"white": white_stats, "black": black_stats},
        "by_time_class": dict(by_time_class),
        "accuracy": {
            "avg_accuracy": round(float(np.mean(accs_all)), 1) if accs_all else None,
            "avg_acpl": round(float(np.mean(acpls_all)), 1) if acpls_all else None,
        },
        "rating_history": rating_history[-100:],
        "playstyle": {
            "archetype": best_arch,
            "summary": ARCHETYPES[best_arch]["summary"],
            "similarity_scores": arch_scores,
            "radar": [
                {"metric": "Aggression", "value": aggression},
                {"metric": "Opening Prep", "value": opening_prep},
                {"metric": "Time Discipline", "value": time_discipline},
                {"metric": "Tactical Accuracy", "value": tactical_acc},
                {"metric": "Endgame", "value": endgame_res},
                {"metric": "Consistency", "value": consistency},
            ],
        },
        "ml_game_clusters": game_clusters,
        "time_management": {
            "games_with_clocks": sum(1 for g in games if g["has_clock_data"]),
            "avg_sec_opening": round(float(np.mean(phase_times["opening"])), 1) if phase_times["opening"] else None,
            "avg_sec_middlegame": round(float(np.mean(phase_times["middlegame"])), 1) if phase_times["middlegame"] else None,
            "avg_sec_endgame": round(float(np.mean(phase_times["endgame"])), 1) if phase_times["endgame"] else None,
            "time_trouble_blunder_multiplier": blunder_mult,
            "low_clock_moves": low_clock_moves,
            "low_clock_blunders": low_clock_blunders,
            "rush_errors_under_2s": rush_errors,
            "time_vs_cpl_correlation": time_cp_corr,
        },
        "openings": opening_list[:30],
        "opponents": opp_list[:25],
        "recommendations": {
            "counters_to_leaks": counter_recs[:6],
            "new_openings_for_style": new_opening_recs,
        },
    }
