import hashlib
import io
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
import chess.pgn
import httpx
from database import get_db
from services.opening_service import opening_service

CLK_RE = re.compile(r"\[%clk\s+(\d+):(\d+):(\d+(?:\.\d+)?)\]")


def parse_clock_seconds(comment: str) -> Optional[float]:
    if not comment:
        return None
    m = CLK_RE.search(comment)
    if not m:
        return None
    h, mn, sec = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return round(h * 3600 + mn * 60 + sec, 2)


def parse_time_control(tc: str) -> Tuple[Optional[float], float, str]:
    '''Returns (base_sec, increment_sec, time_class).'''
    if not tc or tc in ("-", "?"):
        return None, 0.0, "unknown"
    if "/" in tc:
        return None, 0.0, "daily"
    parts = tc.split("+")
    try:
        base = float(parts[0])
        inc = float(parts[1]) if len(parts) > 1 else 0.0
    except ValueError:
        return None, 0.0, "unknown"
    est_total = base + 40 * inc
    if est_total < 180:
        tclass = "bullet"
    elif est_total < 600:
        tclass = "blitz"
    elif est_total < 1800:
        tclass = "rapid"
    else:
        tclass = "classical"
    return base, inc, tclass


def safe_int(val: Any) -> Optional[int]:
    try:
        return int(val)
    except (TypeError, ValueError):
        return None


def resolve_player_id(conn, name: str, platform: Optional[str] = None) -> Optional[int]:
    if not name:
        return None
    if platform:
        row = conn.execute(
            "SELECT player_id FROM player_accounts WHERE platform = ? AND lower(username) = lower(?)",
            (platform, name),
        ).fetchone()
        if row:
            return row["player_id"]
    row = conn.execute(
        "SELECT player_id FROM player_accounts WHERE lower(username) = lower(?) LIMIT 1",
        (name,),
    ).fetchone()
    if row:
        return row["player_id"]
    row = conn.execute(
        "SELECT id FROM players WHERE lower(display_name) = lower(?) LIMIT 1",
        (name,),
    ).fetchone()
    return row["id"] if row else None


def import_pgn_text(
    pgn_text: str,
    source: str = "pgn",
    platform_hint: Optional[str] = None,
    assign_player_id: Optional[int] = None,
    assign_side: str = "auto",  # "auto", "white", "black"
) -> Dict[str, Any]:
    stream = io.StringIO(pgn_text)
    imported = 0
    duplicates = 0
    errors = 0
    game_ids: List[int] = []

    with get_db() as conn:
        while True:
            try:
                game = chess.pgn.read_game(stream)
            except Exception:
                errors += 1
                break
            if game is None:
                break

            headers = game.headers
            white_name = headers.get("White", "Unknown")
            black_name = headers.get("Black", "Unknown")
            date_played = headers.get("UTCDate") or headers.get("Date", "")
            site = headers.get("Site", "")
            event = headers.get("Event", "")
            result = headers.get("Result", "*")
            tc = headers.get("TimeControl", "")
            termination = headers.get("Termination", "")
            white_elo = safe_int(headers.get("WhiteElo"))
            black_elo = safe_int(headers.get("BlackElo"))

            base_sec, inc_sec, time_class = parse_time_control(tc)

            board = game.board()
            move_rows = []
            san_list = []
            prev_white_clk = base_sec
            prev_black_clk = base_sec
            has_clock = 0

            node = game
            ply = 0
            while node.variations:
                next_node = node.variation(0)
                move = next_node.move
                ply += 1
                fen_before = board.fen()
                san = board.san(move)
                uci = move.uci()
                board.push(move)
                fen_after = board.fen()
                san_list.append(san)

                clk = parse_clock_seconds(next_node.comment)
                time_spent = None
                if clk is not None:
                    has_clock = 1
                    is_white = (ply % 2 == 1)
                    prev_clk = prev_white_clk if is_white else prev_black_clk
                    if prev_clk is not None:
                        time_spent = round(max(0.0, prev_clk - clk + inc_sec), 2)
                    if is_white:
                        prev_white_clk = clk
                    else:
                        prev_black_clk = clk

                hit = opening_service.identify_position(fen_after)
                move_rows.append((
                    ply, san, uci, fen_before, fen_after, clk, time_spent,
                    1 if hit else 0, hit["name"] if hit else ""
                ))
                node = next_node

            if ply == 0:
                continue

            # Deduplication hash
            hash_basis = f"{white_name.lower()}|{black_name.lower()}|{date_played}|{result}|{' '.join(san_list)}"
            pgn_hash = hashlib.sha256(hash_basis.encode("utf-8")).hexdigest()

            exists = conn.execute("SELECT id FROM games WHERE pgn_hash = ?", (pgn_hash,)).fetchone()
            if exists:
                duplicates += 1
                continue

            # Opening identification (prefer local ECO trie, fallback to PGN headers)
            det_eco, det_name, book_plies = opening_service.identify_game_opening(san_list)
            eco = det_eco or headers.get("ECO", "")
            opening_name = det_name or headers.get("Opening", "") or headers.get("ECOUrl", "").split("/")[-1].replace("-", " ")

            # Player linking
            white_pid = resolve_player_id(conn, white_name, platform_hint)
            black_pid = resolve_player_id(conn, black_name, platform_hint)
            if assign_player_id:
                if assign_side == "white":
                    white_pid = assign_player_id
                elif assign_side == "black":
                    black_pid = assign_player_id
                else:
                    # Auto: if neither matched, check player's display name or linked accounts; else assign to white if white matches
                    p_row = conn.execute("SELECT display_name FROM players WHERE id = ?", (assign_player_id,)).fetchone()
                    if p_row and p_row["display_name"].lower() == black_name.lower():
                        black_pid = assign_player_id
                    elif p_row and p_row["display_name"].lower() == white_name.lower():
                        white_pid = assign_player_id
                    elif white_pid is None and black_pid is None:
                        white_pid = assign_player_id

            exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=True)
            single_pgn = game.accept(exporter)
            source_game_id = headers.get("Link", "") or site

            cur = conn.execute(
                '''
                INSERT INTO games (
                    pgn_hash, source, source_game_id, event, site, date_played,
                    time_control, time_class, result, termination,
                    white_name, black_name, white_elo, black_elo,
                    white_player_id, black_player_id, eco, opening_name,
                    pgn_text, total_plies, has_clock_data, book_plies
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                (
                    pgn_hash, source, source_game_id, event, site, date_played,
                    tc, time_class, result, termination,
                    white_name, black_name, white_elo, black_elo,
                    white_pid, black_pid, eco, opening_name,
                    single_pgn, ply, has_clock, book_plies,
                ),
            )
            gid = cur.lastrowid
            conn.executemany(
                '''
                INSERT INTO game_moves (
                    game_id, ply, san, uci, fen_before, fen_after,
                    clock_sec, time_spent_sec, is_book, opening_name
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''',
                [(gid, *r) for r in move_rows],
            )
            imported += 1
            game_ids.append(gid)

    return {"imported": imported, "duplicates": duplicates, "errors": errors, "game_ids": game_ids}


async def sync_chesscom_account(player_id: int, username: str, max_months: int = 12) -> Dict[str, Any]:
    headers = {"User-Agent": "LocalChessCoach/1.0 (Linux Mint local chess analyzer)"}
    u = username.strip().lower()
    async with httpx.AsyncClient(timeout=20.0, headers=headers) as client:
        arch_resp = await client.get(f"https://api.chess.com/pub/player/{u}/games/archives")
        if arch_resp.status_code != 200:
            raise ValueError(f"Chess.com API error ({arch_resp.status_code}) for username '{username}'")
        archives = arch_resp.json().get("archives", [])
        target_archives = archives[-max_months:] if max_months > 0 else archives

        total_imported = 0
        total_dupes = 0
        for arch_url in reversed(target_archives):
            g_resp = await client.get(arch_url)
            if g_resp.status_code != 200:
                continue
            games = g_resp.json().get("games", [])
            pgns = [g["pgn"] for g in games if g.get("pgn") and g.get("rules", "chess") == "chess"]
            if pgns:
                res = import_pgn_text(
                    "\n\n".join(pgns),
                    source="chesscom",
                    platform_hint="chesscom",
                    assign_player_id=player_id,
                    assign_side="auto",
                )
                total_imported += res["imported"]
                total_dupes += res["duplicates"]

    with get_db() as conn:
        conn.execute(
            "UPDATE player_accounts SET last_synced_at = ? WHERE player_id = ? AND platform = 'chesscom' AND lower(username) = lower(?)",
            (datetime.utcnow().isoformat(), player_id, username),
        )
    return {"platform": "chesscom", "username": username, "imported": total_imported, "duplicates": total_dupes}


async def sync_lichess_account(player_id: int, username: str, max_games: int = 200) -> Dict[str, Any]:
    headers = {
        "Accept": "application/x-chess-pgn",
        "User-Agent": "LocalChessCoach/1.0",
    }
    params = {"clocks": "true", "opening": "true", "max": max_games}
    async with httpx.AsyncClient(timeout=30.0, headers=headers) as client:
        resp = await client.get(f"https://lichess.org/api/games/user/{username.strip()}", params=params)
        if resp.status_code != 200:
            raise ValueError(f"Lichess API error ({resp.status_code}) for username '{username}'")
        res = import_pgn_text(
            resp.text,
            source="lichess",
            platform_hint="lichess",
            assign_player_id=player_id,
            assign_side="auto",
        )

    with get_db() as conn:
        conn.execute(
            "UPDATE player_accounts SET last_synced_at = ? WHERE player_id = ? AND platform = 'lichess' AND lower(username) = lower(?)",
            (datetime.utcnow().isoformat(), player_id, username),
        )
    return {"platform": "lichess", "username": username, "imported": res["imported"], "duplicates": res["duplicates"]}
