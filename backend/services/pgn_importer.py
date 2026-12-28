import asyncio
import hashlib
import io
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
import chess.pgn
import httpx
from config import load_settings
from database import get_db
from services.opening_service import opening_service

CLK_RE = re.compile(r"\[%clk\s+(\d+):(\d+):(\d+(?:\.\d+)?)\]")
BATCH_COMMIT_SIZE = 50
MAX_CONSECUTIVE_PARSE_ERRORS = 10


def parse_clock_seconds(comment: str) -> Optional[float]:
    if not comment:
        return None
    m = CLK_RE.search(comment)
    if not m:
        return None
    h, mn, sec = int(m.group(1)), int(m.group(2)), float(m.group(3))
    return round(h * 3600 + mn * 60 + sec, 2)


def parse_time_control(tc: str) -> Tuple[Optional[float], float, str]:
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


def get_latest_game_date(username: str, source: str) -> Optional[str]:
    with get_db() as conn:
        row = conn.execute(
            '''
            SELECT MAX(date_played) AS latest
            FROM games
            WHERE source = ? AND (lower(white_name) = lower(?) OR lower(black_name) = lower(?))
              AND date_played LIKE '____.__.__'
            ''',
            (source, username, username),
        ).fetchone()
    return row["latest"] if row and row["latest"] else None


def _flush_batch(
    batch: List[Dict[str, Any]],
    platform_hint: Optional[str],
    assign_player_id: Optional[int],
    assign_side: str,
) -> Tuple[int, int, List[int]]:
    if not batch:
        return 0, 0, []
    imported = 0
    duplicates = 0
    game_ids: List[int] = []
    with get_db() as conn:
        assign_display = None
        if assign_player_id:
            p_row = conn.execute("SELECT display_name FROM players WHERE id = ?", (assign_player_id,)).fetchone()
            assign_display = p_row["display_name"].lower() if p_row else None

        for item in batch:
            exists = conn.execute("SELECT id FROM games WHERE pgn_hash = ?", (item["pgn_hash"],)).fetchone()
            if exists:
                duplicates += 1
                continue

            white_pid = resolve_player_id(conn, item["white_name"], platform_hint)
            black_pid = resolve_player_id(conn, item["black_name"], platform_hint)
            if assign_player_id:
                if assign_side == "white":
                    white_pid = assign_player_id
                elif assign_side == "black":
                    black_pid = assign_player_id
                else:
                    if assign_display and assign_display == item["black_name"].lower():
                        black_pid = assign_player_id
                    elif assign_display and assign_display == item["white_name"].lower():
                        white_pid = assign_player_id
                    elif white_pid is None and black_pid is None:
                        white_pid = assign_player_id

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
                    item["pgn_hash"], item["source"], item["source_game_id"], item["event"], item["site"],
                    item["date_played"], item["tc"], item["time_class"], item["result"], item["termination"],
                    item["white_name"], item["black_name"], item["white_elo"], item["black_elo"],
                    white_pid, black_pid, item["eco"], item["opening_name"],
                    item["single_pgn"], item["ply"], item["has_clock"], item["book_plies"],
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
                [(gid, *r) for r in item["move_rows"]],
            )
            imported += 1
            game_ids.append(gid)
    return imported, duplicates, game_ids


def import_pgn_text(
    pgn_text: str,
    source: str = "pgn",
    platform_hint: Optional[str] = None,
    assign_player_id: Optional[int] = None,
    assign_side: str = "auto",
) -> Dict[str, Any]:
    stream = io.StringIO(pgn_text)
    imported = 0
    duplicates = 0
    skipped_variants = 0
    errors = 0
    consecutive_errors = 0
    game_ids: List[int] = []
    batch: List[Dict[str, Any]] = []

    while True:
        try:
            game = chess.pgn.read_game(stream)
            consecutive_errors = 0
        except Exception:
            errors += 1
            consecutive_errors += 1
            if consecutive_errors >= MAX_CONSECUTIVE_PARSE_ERRORS:
                break
            continue

        if game is None:
            break

        headers = game.headers
        variant = (headers.get("Variant") or "Standard").strip()
        if variant and variant.lower() != "standard":
            skipped_variants += 1
            continue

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

        try:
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
        except Exception:
            errors += 1
            continue

        if ply == 0:
            continue

        hash_basis = f"{white_name.lower()}|{black_name.lower()}|{date_played}|{result}|{' '.join(san_list)}"
        pgn_hash = hashlib.sha256(hash_basis.encode("utf-8")).hexdigest()

        det_eco, det_name, book_plies = opening_service.identify_game_opening(san_list)
        eco = det_eco or headers.get("ECO", "")
        opening_name = det_name or headers.get("Opening", "") or headers.get("ECOUrl", "").split("/")[-1].replace("-", " ")

        exporter = chess.pgn.StringExporter(headers=True, variations=False, comments=True)
        single_pgn = game.accept(exporter)
        source_game_id = headers.get("Link", "") or site

        batch.append({
            "pgn_hash": pgn_hash, "source": source, "source_game_id": source_game_id,
            "event": event, "site": site, "date_played": date_played,
            "tc": tc, "time_class": time_class, "result": result, "termination": termination,
            "white_name": white_name, "black_name": black_name,
            "white_elo": white_elo, "black_elo": black_elo,
            "eco": eco, "opening_name": opening_name, "single_pgn": single_pgn,
            "ply": ply, "has_clock": has_clock, "book_plies": book_plies,
            "move_rows": move_rows,
        })

        if len(batch) >= BATCH_COMMIT_SIZE:
            imp, dup, gids = _flush_batch(batch, platform_hint, assign_player_id, assign_side)
            imported += imp
            duplicates += dup
            game_ids.extend(gids)
            batch.clear()

    if batch:
        imp, dup, gids = _flush_batch(batch, platform_hint, assign_player_id, assign_side)
        imported += imp
        duplicates += dup
        game_ids.extend(gids)

    return {
        "imported": imported,
        "duplicates": duplicates,
        "skipped_variants": skipped_variants,
        "errors": errors,
        "game_ids": game_ids,
    }


def _archive_ym(url: str) -> Tuple[int, int]:
    parts = url.rstrip("/").split("/")
    try:
        return int(parts[-2]), int(parts[-1])
    except Exception:
        return (0, 0)


async def sync_chesscom_account(player_id: int, username: str, sync_mode: str = "incremental") -> Dict[str, Any]:
    headers = {"User-Agent": "LocalChessCoach/4.0 (Linux Mint local chess analyzer)"}
    u = username.strip().lower()
    async with httpx.AsyncClient(timeout=30.0, headers=headers) as client:
        arch_resp = await client.get(f"https://api.chess.com/pub/player/{u}/games/archives")
        if arch_resp.status_code != 200:
            raise ValueError(f"Chess.com API error ({arch_resp.status_code}) for username '{username}'")
        archives = arch_resp.json().get("archives", [])

        effective_mode = sync_mode
        if sync_mode == "recent_3m":
            target_archives = archives[-3:]
        elif sync_mode == "recent_12m":
            target_archives = archives[-12:]
        elif sync_mode == "all_time":
            target_archives = archives
        else:
            latest = await asyncio.to_thread(get_latest_game_date, username, "chesscom")
            if latest:
                y, m = int(latest[:4]), int(latest[5:7])
                target_archives = [a for a in archives if _archive_ym(a) >= (y, m)]
                effective_mode = f"incremental (since {y}-{m:02d})"
            else:
                target_archives = archives
                effective_mode = "incremental (initial full pull)"

        total_imported = 0
        total_dupes = 0
        archives_scanned = 0
        for arch_url in reversed(target_archives):
            g_resp = await client.get(arch_url)
            if g_resp.status_code != 200:
                continue
            archives_scanned += 1
            games = g_resp.json().get("games", [])
            pgns = [g["pgn"] for g in games if g.get("pgn") and g.get("rules", "chess") == "chess"]
            if pgns:
                res = await asyncio.to_thread(
                    import_pgn_text,
                    "\n\n".join(pgns),
                    "chesscom",
                    "chesscom",
                    player_id,
                    "auto",
                )
                total_imported += res["imported"]
                total_dupes += res["duplicates"]

    def _touch_sync():
        with get_db() as conn:
            conn.execute(
                "UPDATE player_accounts SET last_synced_at = ? WHERE player_id = ? AND platform = 'chesscom' AND lower(username) = lower(?)",
                (datetime.now(timezone.utc).isoformat(), player_id, username),
            )

    await asyncio.to_thread(_touch_sync)
    return {
        "platform": "chesscom",
        "username": username,
        "mode": effective_mode,
        "archives_scanned": archives_scanned,
        "imported": total_imported,
        "duplicates": total_dupes,
    }


async def sync_lichess_account(player_id: int, username: str, sync_mode: str = "incremental") -> Dict[str, Any]:
    settings = load_settings()
    headers = {
        "Accept": "application/x-chess-pgn",
        "User-Agent": "LocalChessCoach/4.0",
    }
    token = (settings.get("api_keys", {}) or {}).get("lichess", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    params: Dict[str, Any] = {"clocks": "true", "opening": "true"}
    effective_mode = sync_mode

    if sync_mode == "recent_3m":
        params["max"] = 200
    elif sync_mode == "recent_12m":
        params["max"] = 500
    elif sync_mode == "all_time":
        pass
    else:
        latest = await asyncio.to_thread(get_latest_game_date, username, "lichess")
        if latest:
            try:
                dt = datetime.strptime(latest, "%Y.%m.%d").replace(tzinfo=timezone.utc)
                params["since"] = int((dt.timestamp() - 86400) * 1000)
                effective_mode = f"incremental (since {latest})"
            except Exception:
                pass
        else:
            effective_mode = "incremental (initial full pull)"

    async with httpx.AsyncClient(timeout=120.0, headers=headers) as client:
        resp = await client.get(f"https://lichess.org/api/games/user/{username.strip()}", params=params)
        if resp.status_code != 200:
            raise ValueError(f"Lichess API error ({resp.status_code}) for username '{username}'")
        res = await asyncio.to_thread(
            import_pgn_text,
            resp.text,
            "lichess",
            "lichess",
            player_id,
            "auto",
        )

    def _touch_sync():
        with get_db() as conn:
            conn.execute(
                "UPDATE player_accounts SET last_synced_at = ? WHERE player_id = ? AND platform = 'lichess' AND lower(username) = lower(?)",
                (datetime.now(timezone.utc).isoformat(), player_id, username),
            )

    await asyncio.to_thread(_touch_sync)
    return {
        "platform": "lichess",
        "username": username,
        "mode": effective_mode,
        "imported": res["imported"],
        "duplicates": res["duplicates"],
        "skipped_variants": res["skipped_variants"],
    }
