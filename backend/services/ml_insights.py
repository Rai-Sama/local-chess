from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
import numpy as np
from database import get_db
from services.opening_service import opening_service
from services.phase_metrics import (
    classify_archetype,
    finalize_side_bucket,
    init_side_bucket,
    is_unknown_or_bot_game,
    parse_base_seconds,
    parse_pgn_date,
    wilson_lower_bound,
)
from services.repertoire_data import (
    ARCHETYPES,
    BLACK_REPERTOIRE_RECS,
    COUNTER_MAP,
    WHITE_REPERTOIRE_RECS,
)

ACCOUNT_PALETTE = [
    "#38bdf8",  # sky
    "#10b981",  # emerald
    "#f59e0b",  # amber
    "#a855f7",  # purple
    "#fb7185",  # rose
    "#2dd4bf",  # teal
]


def _find_opening_moves_for_name(eco: str, name: str, fallback_san: List[str]) -> str:
    for item in opening_service.all_openings:
        if item["name"].lower() == (name or "").lower():
            return item["moves"]
    for item in opening_service.all_openings:
        if eco and item["eco"].lower() == eco.lower():
            return item["moves"]
    return " ".join(fallback_san[:10])


def _compute_slice_metrics(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(records)
    if n == 0:
        return {"games": 0, "score_pct": None, "avg_accuracy": None, "blunders_per_game": None, "conversion_pct": None}
    wins = sum(1 for r in records if r["outcome"] == "win")
    draws = sum(1 for r in records if r["outcome"] == "draw")
    score_pct = round(100.0 * (wins + 0.5 * draws) / n, 1)
    an = [r for r in records if r["is_analyzed"]]
    accs = [r["acc"] for r in an if r["acc"] is not None]
    avg_acc = round(float(np.mean(accs)), 1) if accs else None
    bpg = round(sum(r["blunders"] for r in an) / len(an), 2) if an else None
    reached = sum(1 for r in an if r["reached_winning"])
    conv = sum(1 for r in an if r["reached_winning"] and r["outcome"] == "win")
    conv_pct = round(100.0 * conv / reached, 1) if reached else None
    return {
        "games": n,
        "analyzed_games": len(an),
        "score_pct": score_pct,
        "avg_accuracy": avg_acc,
        "blunders_per_game": bpg,
        "conversion_pct": conv_pct,
    }


def _build_action_report(
    summary_combined: Dict[str, Any],
    summary_white: Dict[str, Any],
    summary_black: Dict[str, Any],
    all_openings_sorted: List[Dict[str, Any]],
    blunder_mult: Any,
    win_after_loss: Any,
    win_after_win: Any,
    blunder_breakdown: List[Dict[str, Any]],
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    going_right: List[Dict[str, Any]] = []
    needs_work: List[Dict[str, Any]] = []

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

    # Top blunder cause insight
    non_empty_causes = [b for b in blunder_breakdown if b["count"] > 0]
    if non_empty_causes:
        top_cause = max(non_empty_causes, key=lambda b: b["count"])
        if top_cause["pct"] >= 25:
            needs_work.append({
                "title": f"#1 Blunder Cause: {top_cause['label']} ({top_cause['pct']}%)",
                "detail": f"{top_cause['count']} of your blunders fall into '{top_cause['label']}'. {top_cause['advice']}",
            })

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
                "detail": f"You reached +3.0 or better in {adv['reached_winning']} games but only converted {adv['conversion_pct']}%. Drill these in the Blunder Drills tab.",
            })

    res_stat = summary_combined["resourcefulness"]
    if res_stat["reached_losing"] >= 5 and res_stat["save_pct"] >= 20:
        going_right.append({
            "title": f"Resourceful Defender ({res_stat['save_pct']}% saved)",
            "detail": f"You salvaged {res_stat['saved_games']} of {res_stat['reached_losing']} games after falling behind by -3.0 or worse.",
        })

    if blunder_mult and blunder_mult >= 1.8:
        needs_work.append({
            "title": f"Time-Trouble Blunders ({blunder_mult}x spike)",
            "detail": f"Your blunder rate jumps {blunder_mult}x when low on clock compared to >50% time remaining.",
        })

    if win_after_loss is not None and win_after_win is not None and (win_after_win - win_after_loss) >= 10.0:
        needs_work.append({
            "title": f"Post-Loss Tilt Detected ({win_after_loss}% vs {win_after_win}%)",
            "detail": f"Your win rate drops from {win_after_win}% after a win to {win_after_loss}% right after a loss. Take a 5-minute break after tough losses.",
        })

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

    return going_right, needs_work


def compute_player_insights(
    player_id: int,
    time_class: str = "all",
    include_unknown: bool = False,
    date_range: str = "all",
    account_filter: str = "all",
) -> Dict[str, Any]:
    with get_db() as conn:
        player = conn.execute("SELECT * FROM players WHERE id = ?", (player_id,)).fetchone()
        if not player:
            raise ValueError(f"Player {player_id} not found")
        accounts = [
            dict(r) for r in conn.execute(
                "SELECT id, platform, username, last_synced_at FROM player_accounts WHERE player_id = ? ORDER BY platform, username",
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
            "available_accounts": [],
            "total_games": 0,
            "excluded_unknown_count": 0,
            "time_class_counts": {},
            "message": "No games stored for this player yet. Import PGNs or sync a Chess.com/Lichess account.",
        }

    cutoff_dt = None
    if date_range in ("30d", "90d", "365d"):
        cutoff_dt = datetime.now(timezone.utc) - timedelta(days=int(date_range[:-1]))

    time_class_counts: Dict[str, int] = defaultdict(int)
    account_game_counts: Dict[str, Dict[str, Any]] = {}
    excluded_unknown_count = 0
    filtered_games: List[Dict[str, Any]] = []

    for g in all_games:
        if cutoff_dt:
            gdt = parse_pgn_date(g.get("date_played", ""))
            if gdt and gdt < cutoff_dt:
                continue

        is_white = (g["white_player_id"] == player_id)
        player_uname = g["white_name"] if is_white else g["black_name"]
        opp_name = g["black_name"] if is_white else g["white_name"]
        platform = (g.get("source") or "pgn").lower()
        acct_key = f"{platform}:{player_uname.lower()}"

        unk = is_unknown_or_bot_game(g, opp_name)
        tc = "unknown" if unk else (g.get("time_class") or "unknown").lower()

        if acct_key not in account_game_counts:
            account_game_counts[acct_key] = {
                "key": acct_key,
                "platform": platform,
                "username": player_uname,
                "label": f"{player_uname} ({platform})",
                "games": 0,
            }
        if not unk or include_unknown:
            account_game_counts[acct_key]["games"] += 1

        if account_filter != "all" and acct_key != account_filter.lower():
            continue

        time_class_counts[tc] += 1

        if unk and not include_unknown and time_class != "unknown":
            excluded_unknown_count += 1
            continue
        if time_class != "all" and tc != time_class:
            continue
        filtered_games.append(g)

    available_accounts = sorted(account_game_counts.values(), key=lambda a: (-a["games"], a["label"]))

    if not filtered_games:
        return {
            "player": dict(player),
            "accounts": accounts,
            "available_accounts": available_accounts,
            "total_games": 0,
            "excluded_unknown_count": excluded_unknown_count,
            "time_class_counts": dict(time_class_counts),
            "filters": {
                "time_class": time_class,
                "include_unknown": include_unknown,
                "date_range": date_range,
                "account_filter": account_filter,
            },
            "message": f"No games match the current filters (time_class='{time_class}', account='{account_filter}', date_range='{date_range}').",
        }

    game_ids = [g["id"] for g in filtered_games]
    moves_by_game: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    with get_db() as conn:
        for i in range(0, len(game_ids), 500):
            chunk = game_ids[i:i + 500]
            placeholders = ",".join("?" for _ in chunk)
            rows = conn.execute(
                f"SELECT * FROM game_moves WHERE game_id IN ({placeholders}) ORDER BY game_id, ply",
                chunk,
            ).fetchall()
            for r in rows:
                moves_by_game[r["game_id"]].append(dict(r))

    sides = {
        "combined": init_side_bucket(),
        "white": init_side_bucket(),
        "black": init_side_bucket(),
    }
    opponents = defaultdict(lambda: {"opponent": "", "games": 0, "wins": 0, "draws": 0, "losses": 0, "as_white_wins": 0, "as_black_wins": 0})
    openings = defaultdict(lambda: {"eco": "", "name": "", "color": "", "games": 0, "wins": 0, "draws": 0, "losses": 0, "accs": [], "sample_san": []})

    # Per-account rating series (never mixes Lichess & Chess.com scales into one jagged line)
    rating_by_account: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    rating_account_meta: Dict[str, Dict[str, Any]] = {}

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

    # Blunder cause taxonomy
    blunder_causes = {
        "time_scramble": {"key": "time_scramble", "label": "Time-Scramble (<30s)", "count": 0, "advice": "Play simpler, forcing moves faster in the middlegame to preserve at least 45 seconds for the finish.", "sample": None},
        "mate_oversight": {"key": "mate_oversight", "label": "Missed / Allowed Mate", "count": 0, "advice": "Before every move, run a 2-second king-safety & back-rank check for both kings.", "sample": None},
        "opening_trap": {"key": "opening_trap", "label": "Opening Trap (Moves 1–10)", "count": 0, "advice": "Drill your recurring early deviations below so you stop dropping material out of the opening.", "sample": None},
        "middlegame_tactics": {"key": "middlegame_tactics", "label": "Middlegame Tactics (11–25)", "count": 0, "advice": "Use the Blunder Drills tab to practice spotting hanging pieces, forks, and pins before moving.", "sample": None},
        "endgame_slip": {"key": "endgame_slip", "label": "Endgame Conversion Slip (26+)", "count": 0, "advice": "Activate your king early in endgames and double-check pawn races & opposition.", "sample": None},
    }

    # Recurring early deviations (drop >= 150cp on or before move 12)
    early_dev_buckets = defaultdict(lambda: {"eco": "", "name": "", "color": "", "count": 0, "move_nums": [], "cp_losses": [], "sample_san": [], "worst_game": None})

    blown_wins_list: List[Dict[str, Any]] = []
    worst_blunders_list: List[Dict[str, Any]] = []
    time_collapse_list: List[Dict[str, Any]] = []
    blunder_puzzles: List[Dict[str, Any]] = []
    seen_puzzle_fens = set()
    chronological_records: List[Dict[str, Any]] = []

    book_depths = []
    endgame_scores = []
    short_decisive_games = 0

    for g in filtered_games:
        is_white = (g["white_player_id"] == player_id)
        color = "white" if is_white else "black"
        is_analyzed = (g["analyzed"] == 1)
        player_uname = g["white_name"] if is_white else g["black_name"]
        platform = (g.get("source") or "pgn").lower()
        acct_key = f"{platform}:{player_uname.lower()}"

        res = g["result"]
        if (is_white and res == "1-0") or (not is_white and res == "0-1"):
            outcome = "win"
        elif res == "1/2-1/2":
            outcome = "draw"
        elif res in ("1-0", "0-1"):
            outcome = "loss"
        else:
            outcome = "unknown"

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
            if acct_key not in rating_account_meta:
                c_idx = len(rating_account_meta) % len(ACCOUNT_PALETTE)
                rating_account_meta[acct_key] = {
                    "key": acct_key,
                    "platform": platform,
                    "username": player_uname,
                    "label": f"{player_uname} ({platform})",
                    "color": ACCOUNT_PALETTE[c_idx],
                }
            rating_by_account[acct_key].append({
                "game_id": g["id"],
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
            if is_analyzed:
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
        if is_analyzed and acc is not None:
            openings[op_key]["accs"].append(acc)
        if not openings[op_key]["sample_san"] and gmoves:
            openings[op_key]["sample_san"] = [m["san"] for m in gmoves[:10]]

        base_sec = parse_base_seconds(g.get("time_control", ""))
        max_player_eval = -99999
        min_player_eval = 99999
        first_blunder_move = None
        worst_mv = None
        worst_low_clk_mv = None
        recorded_early_dev = False
        prev_mate_in = None

        for mv in gmoves:
            ply = mv["ply"]
            mv_is_white = (ply % 2 == 1)
            move_num = (ply + 1) // 2

            ev = mv.get("eval_cp")
            cur_mate = mv.get("mate_in")
            if ev is not None and is_analyzed:
                pov_ev = ev if is_white else -ev
                if pov_ev > max_player_eval:
                    max_player_eval = pov_ev
                if pov_ev < min_player_eval:
                    min_player_eval = pov_ev

            if mv_is_white != is_white:
                prev_mate_in = cur_mate
                continue

            t_spent = mv.get("time_spent_sec")
            clk = mv.get("clock_sec")
            cp_loss = mv.get("cp_loss")
            cls = mv.get("classification", "")

            if t_spent is not None and t_spent < 600:
                if move_num <= 10:
                    phase_times["opening"].append(t_spent)
                elif move_num <= 25:
                    phase_times["middlegame"].append(t_spent)
                else:
                    phase_times["endgame"].append(t_spent)
                if is_analyzed and cp_loss is not None and t_spent <= 2.0 and cp_loss >= 150:
                    rush_errors += 1

            if is_analyzed and cp_loss is not None:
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

                # Recurring early opening deviations (<= move 12, cp_loss >= 150)
                if not recorded_early_dev and move_num <= 12 and cp_loss >= 150:
                    recorded_early_dev = True
                    ed = early_dev_buckets[op_key]
                    ed["eco"] = op_eco
                    ed["name"] = op_name
                    ed["color"] = color
                    ed["count"] += 1
                    ed["move_nums"].append(move_num)
                    ed["cp_losses"].append(cp_loss)
                    if not ed["sample_san"]:
                        ed["sample_san"] = [m["san"] for m in gmoves[:10]]
                    if ed["worst_game"] is None or cp_loss > ed["worst_game"]["cp_loss"]:
                        ed["worst_game"] = {
                            "game_id": g["id"], "ply": ply, "move_num": move_num,
                            "san": mv["san"], "best_move_san": mv.get("best_move_san") or "",
                            "cp_loss": cp_loss, "opponent": opp_name, "color": color,
                        }

                if cls == "blunder":
                    if first_blunder_move is None:
                        first_blunder_move = move_num

                    mv_summary = {
                        "game_id": g["id"], "ply": ply, "move_num": move_num,
                        "san": mv["san"], "best_move_san": mv.get("best_move_san") or "",
                        "cp_loss": cp_loss, "opponent": opp_name, "color": color,
                        "result": outcome, "date": g["date_played"],
                        "opening": f"{op_eco} {op_name}".strip(),
                    }
                    if worst_mv is None or cp_loss > worst_mv["cp_loss"]:
                        worst_mv = mv_summary

                    # Classify blunder cause
                    if clk is not None and clk < 30.0:
                        ckey = "time_scramble"
                    elif cur_mate is not None or prev_mate_in is not None:
                        ckey = "mate_oversight"
                    elif move_num <= 10:
                        ckey = "opening_trap"
                    elif move_num >= 26:
                        ckey = "endgame_slip"
                    else:
                        ckey = "middlegame_tactics"
                    blunder_causes[ckey]["count"] += 1
                    if blunder_causes[ckey]["sample"] is None or cp_loss > blunder_causes[ckey]["sample"]["cp_loss"]:
                        blunder_causes[ckey]["sample"] = mv_summary

                    # Collect interactive Blunder Drill puzzle
                    fen_before = mv.get("fen_before")
                    best_uci = mv.get("best_move_uci")
                    best_san = mv.get("best_move_san")
                    if (
                        cp_loss >= 250
                        and fen_before
                        and best_uci
                        and best_san
                        and best_uci != mv["uci"]
                        and fen_before not in seen_puzzle_fens
                    ):
                        seen_puzzle_fens.add(fen_before)
                        blunder_puzzles.append({
                            "game_id": g["id"],
                            "ply": ply,
                            "move_num": move_num,
                            "fen_before": fen_before,
                            "played_san": mv["san"],
                            "played_uci": mv["uci"],
                            "best_move_san": best_san,
                            "best_move_uci": best_uci,
                            "cp_loss": cp_loss,
                            "color": color,
                            "opponent": opp_name,
                            "date": g["date_played"],
                            "opening": f"{op_eco} {op_name}".strip(),
                        })

            if clk is not None and is_analyzed:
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
                            "game_id": g["id"], "ply": ply, "move_num": move_num,
                            "san": mv["san"], "best_move_san": mv.get("best_move_san") or "",
                            "cp_loss": cp_loss or 0, "clock_sec": round(clk, 1),
                            "opponent": opp_name, "color": color, "result": outcome,
                            "date": g["date_played"],
                        }

            prev_mate_in = cur_mate

        if first_blunder_move is not None:
            for skey in ("combined", color):
                sides[skey]["first_blunder_moves"].append(first_blunder_move)

        if worst_mv:
            worst_blunders_list.append(worst_mv)
        if worst_low_clk_mv:
            time_collapse_list.append(worst_low_clk_mv)

        reached_win = bool(is_analyzed and max_player_eval >= 300)
        if is_analyzed and outcome in ("win", "draw", "loss"):
            if reached_win:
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

        if outcome in ("win", "draw", "loss"):
            chronological_records.append({
                "outcome": outcome,
                "is_analyzed": is_analyzed,
                "acc": acc,
                "blunders": g_blunders,
                "reached_winning": reached_win,
            })

    summary_combined = finalize_side_bucket(sides["combined"])
    summary_white = finalize_side_bucket(sides["white"])
    summary_black = finalize_side_bucket(sides["black"])

    # Recent vs Baseline Delta (last 30 games vs prior history)
    recent_vs_baseline = None
    if len(chronological_records) >= 16:
        window = min(30, len(chronological_records) // 2)
        recent_slice = chronological_records[-window:]
        base_slice = chronological_records[:-window]
        r_m = _compute_slice_metrics(recent_slice)
        b_m = _compute_slice_metrics(base_slice)

        def _delta(a, b):
            return round(a - b, 2) if (a is not None and b is not None) else None

        recent_vs_baseline = {
            "window_games": window,
            "baseline_games": len(base_slice),
            "recent": r_m,
            "baseline": b_m,
            "deltas": {
                "score_pct": _delta(r_m["score_pct"], b_m["score_pct"]),
                "avg_accuracy": _delta(r_m["avg_accuracy"], b_m["avg_accuracy"]),
                "blunders_per_game": _delta(r_m["blunders_per_game"], b_m["blunders_per_game"]),
                "conversion_pct": _delta(r_m["conversion_pct"], b_m["conversion_pct"]),
            },
        }

    # Finalize Blunder Breakdown
    total_bl_classified = sum(v["count"] for v in blunder_causes.values()) or 1
    blunder_breakdown = sorted(
        [
            {
                **v,
                "pct": round(100.0 * v["count"] / total_bl_classified, 1) if v["count"] else 0.0,
            }
            for v in blunder_causes.values()
        ],
        key=lambda x: -x["count"],
    )

    # Finalize Early Deviations
    early_deviations = []
    for _, ed in early_dev_buckets.items():
        if ed["count"] >= 2:
            early_deviations.append({
                "eco": ed["eco"],
                "name": ed["name"],
                "color": ed["color"],
                "count": ed["count"],
                "avg_move_num": round(float(np.mean(ed["move_nums"])), 1),
                "avg_cp_loss": round(float(np.mean(ed["cp_losses"])), 0),
                "moves": _find_opening_moves_for_name(ed["eco"], ed["name"], ed["sample_san"]),
                "worst_game": ed["worst_game"],
            })
    early_deviations.sort(key=lambda x: (-x["count"], -x["avg_cp_loss"]))

    # Finalize Per-Account Rating Progress (trim each account to last 300 rated games for crisp charts)
    rating_accounts = []
    rating_series_by_account: Dict[str, List[Dict[str, Any]]] = {}
    for akey, meta in rating_account_meta.items():
        pts = rating_by_account[akey][-300:]
        if not pts:
            continue
        elos = [p["elo"] for p in pts]
        rating_accounts.append({
            **meta,
            "games": len(rating_by_account[akey]),
            "latest_elo": elos[-1],
            "min_elo": min(elos),
            "max_elo": max(elos),
            "delta_elo": elos[-1] - elos[0] if len(elos) >= 2 else 0,
        })
        rating_series_by_account[akey] = pts
    rating_accounts.sort(key=lambda a: -a["games"])

    clock_chart = []
    for k in ("plenty", "mid", "low", "scramble"):
        cb = clock_buckets[k]
        rate = round(100.0 * cb["blunders"] / cb["moves"], 2) if cb["moves"] >= 5 else None
        clock_chart.append({
            "bucket": k, "label": cb["label"], "moves": cb["moves"],
            "blunders": cb["blunders"], "blunder_rate_pct": rate,
        })

    plenty_rate = clock_chart[0]["blunder_rate_pct"]
    scramble_rate = clock_chart[3]["blunder_rate_pct"] or clock_chart[2]["blunder_rate_pct"]
    blunder_mult = round(scramble_rate / max(plenty_rate, 0.2), 2) if (plenty_rate is not None and scramble_rate is not None) else None

    total = len(filtered_games)
    win_rate = summary_combined["win_rate_pct"]
    aggression = round(min(100.0, max(20.0, 35.0 + 90.0 * (short_decisive_games / total))), 1)
    opening_prep = round(min(100.0, max(15.0, (np.mean(book_depths) / 14.0) * 100.0)), 1)
    time_discipline = round(min(100.0, max(20.0, 85.0 - min(40.0, rush_errors * 1.5) - ((blunder_mult or 1.0) - 1.0) * 12.0)), 1)
    tactical_acc = summary_combined["avg_accuracy"] if summary_combined["avg_accuracy"] is not None else round(45.0 + win_rate * 0.4, 1)
    endgame_res = round(float(np.mean(endgame_scores)) * 100.0, 1) if endgame_scores else win_rate
    consistency = round(max(20.0, 100.0 - float(np.std(sides["combined"]["accs"])) * 2.5), 1) if len(sides["combined"]["accs"]) >= 3 else 65.0

    best_arch = classify_archetype([aggression, opening_prep, time_discipline, tactical_acc, endgame_res, consistency])

    white_openings, black_openings = [], []
    played_white_ecos, played_black_ecos = set(), set()
    for _, op in openings.items():
        g_cnt = op["games"]
        score = op["wins"] + 0.5 * op["draws"]
        entry = {
            "eco": op["eco"], "name": op["name"], "color": op["color"],
            "games": g_cnt, "wins": op["wins"], "draws": op["draws"], "losses": op["losses"],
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

    counter_recs = []
    for op in all_openings_sorted:
        if op["games"] >= 3 and op["score_pct"] < 48.0:
            matched = []
            for key, counters in COUNTER_MAP.items():
                if key.lower() in op["name"].lower():
                    side_matched = [c for c in counters if c.get("for_side") == op["color"]]
                    matched = side_matched or counters
                    break
            counter_recs.append({
                "for_side": op["color"], "struggling_opening": op["name"], "eco": op["eco"],
                "games": op["games"], "score_pct": op["score_pct"], "low_sample": op["low_sample"],
                "moves": op["moves"],
                "suggested_counters": matched or [{
                    "for_side": op["color"],
                    "counter": f"Drill main line of {op['name']} as {op['color'].title()}",
                    "eco": op["eco"], "moves": op["moves"],
                    "reason": "Open this line on the Analysis Board with Stockfish arrows to find your earliest deviation.",
                }],
            })

    pref_styles = set(ARCHETYPES[best_arch]["preferred_styles"])
    rec_white = sorted([r for r in WHITE_REPERTOIRE_RECS if r["eco"] not in played_white_ecos], key=lambda r: (0 if r["style"] in pref_styles else 1))
    rec_black = sorted([r for r in BLACK_REPERTOIRE_RECS if r["eco"] not in played_black_ecos], key=lambda r: (0 if r["style"] in pref_styles else 1))

    win_after_loss = round(100.0 * after_loss["wins"] / after_loss["games"], 1) if after_loss["games"] >= 5 else None
    win_after_win = round(100.0 * after_win["wins"] / after_win["games"], 1) if after_win["games"] >= 5 else None

    going_right, needs_work = _build_action_report(
        summary_combined, summary_white, summary_black, all_openings_sorted,
        blunder_mult, win_after_loss, win_after_win, blunder_breakdown,
    )

    blown_wins_list.sort(key=lambda x: -x["cp_loss"])
    worst_blunders_list.sort(key=lambda x: -x["cp_loss"])
    time_collapse_list.sort(key=lambda x: -x["cp_loss"])
    # Prioritize most recent severe blunder puzzles
    blunder_puzzles.reverse()

    opp_list = sorted(
        [{**o, "score_pct": round(100.0 * (o["wins"] + 0.5 * o["draws"]) / o["games"], 1)} for o in opponents.values()],
        key=lambda x: (-x["games"], -x["score_pct"]),
    )

    return {
        "player": dict(player),
        "accounts": accounts,
        "available_accounts": available_accounts,
        "filters": {
            "time_class": time_class,
            "include_unknown": include_unknown,
            "date_range": date_range,
            "account_filter": account_filter,
        },
        "time_class_counts": dict(time_class_counts),
        "excluded_unknown_count": excluded_unknown_count,
        "total_games": total,
        "analyzed_games": summary_combined["analyzed_games"],
        "sides": {"combined": summary_combined, "white": summary_white, "black": summary_black},
        "recent_vs_baseline": recent_vs_baseline,
        "blunder_breakdown": blunder_breakdown,
        "early_deviations": early_deviations[:8],
        "blunder_puzzles": blunder_puzzles[:25],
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
        "rating_accounts": rating_accounts,
        "rating_series_by_account": rating_series_by_account,
        "time_management": {
            "games_with_clocks": sum(1 for g in filtered_games if g["has_clock_data"]),
            "avg_sec_opening": round(float(np.mean(phase_times["opening"])), 1) if phase_times["opening"] else None,
            "avg_sec_middlegame": round(float(np.mean(phase_times["middlegame"])), 1) if phase_times["middlegame"] else None,
            "avg_sec_endgame": round(float(np.mean(phase_times["endgame"])), 1) if phase_times["endgame"] else None,
            "clock_buckets": clock_chart,
            "time_trouble_blunder_multiplier": blunder_mult,
            "rush_errors_under_2s": rush_errors,
            "tilt": {
                "win_rate_after_win": win_after_win, "games_after_win": after_win["games"],
                "win_rate_after_loss": win_after_loss, "games_after_loss": after_loss["games"],
            },
            "time_collapses": time_collapse_list[:8],
        },
        "openings": {"white": white_openings[:30], "black": black_openings[:30], "combined": all_openings_sorted[:40]},
        "opponents": opp_list[:40],
        "recommendations": {
            "counters_to_leaks": counter_recs[:8],
            "new_openings_white": rec_white[:4],
            "new_openings_black": rec_black[:4],
        },
    }
