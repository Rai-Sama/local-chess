from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from config import load_settings
from database import get_db
from services.analysis_queue import analysis_queue
from services.pgn_importer import sync_chesscom_account, sync_lichess_account

router = APIRouter(prefix="/api/players", tags=["players"])


class PlayerCreate(BaseModel):
    display_name: str
    notes: str = ""


class AccountLink(BaseModel):
    platform: str
    username: str


class SyncRequest(BaseModel):
    sync_mode: str = "incremental"
    auto_analyze: Optional[bool] = None


@router.get("")
def list_players():
    with get_db() as conn:
        players = [dict(r) for r in conn.execute("SELECT * FROM players ORDER BY display_name ASC").fetchall()]
        for p in players:
            p["accounts"] = [
                dict(a) for a in conn.execute(
                    "SELECT * FROM player_accounts WHERE player_id = ? ORDER BY platform, username", (p["id"],)
                ).fetchall()
            ]
            row = conn.execute(
                '''
                SELECT COUNT(*) AS total,
                       SUM(CASE WHEN analyzed = 1 THEN 1 ELSE 0 END) AS analyzed_count
                FROM games WHERE white_player_id = ? OR black_player_id = ?
                ''',
                (p["id"], p["id"]),
            ).fetchone()
            p["game_count"] = row["total"] or 0
            p["analyzed_count"] = row["analyzed_count"] or 0
    return players


@router.post("")
def create_player(body: PlayerCreate):
    name = body.display_name.strip()
    if not name:
        raise HTTPException(400, "Player name is required")
    with get_db() as conn:
        try:
            cur = conn.execute("INSERT INTO players (display_name, notes) VALUES (?, ?)", (name, body.notes))
            pid = cur.lastrowid
            conn.execute("UPDATE games SET white_player_id = ? WHERE white_player_id IS NULL AND lower(white_name) = lower(?)", (pid, name))
            conn.execute("UPDATE games SET black_player_id = ? WHERE black_player_id IS NULL AND lower(black_name) = lower(?)", (pid, name))
        except Exception as exc:
            raise HTTPException(400, f"Could not create player: {exc}")
        row = conn.execute("SELECT * FROM players WHERE id = ?", (pid,)).fetchone()
    return dict(row)


@router.delete("/{player_id}")
def delete_player(player_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM players WHERE id = ?", (player_id,))
    return {"ok": True}


@router.post("/{player_id}/accounts")
def add_account(player_id: int, body: AccountLink):
    platform = body.platform.strip().lower()
    username = body.username.strip()
    if platform not in ("chesscom", "lichess", "otb", "other"):
        raise HTTPException(400, "Platform must be chesscom, lichess, otb, or other")
    if not username:
        raise HTTPException(400, "Username is required")
    with get_db() as conn:
        try:
            conn.execute(
                "INSERT INTO player_accounts (player_id, platform, username) VALUES (?, ?, ?)",
                (player_id, platform, username),
            )
            # Scope retroactive game linking to matching platform so identical usernames on different sites don't collide
            if platform in ("chesscom", "lichess"):
                conn.execute(
                    "UPDATE games SET white_player_id = ? WHERE lower(white_name) = lower(?) AND source = ?",
                    (player_id, username, platform),
                )
                conn.execute(
                    "UPDATE games SET black_player_id = ? WHERE lower(black_name) = lower(?) AND source = ?",
                    (player_id, username, platform),
                )
            else:
                conn.execute(
                    "UPDATE games SET white_player_id = ? WHERE white_player_id IS NULL AND lower(white_name) = lower(?)",
                    (player_id, username),
                )
                conn.execute(
                    "UPDATE games SET black_player_id = ? WHERE black_player_id IS NULL AND lower(black_name) = lower(?)",
                    (player_id, username),
                )
        except Exception as exc:
            raise HTTPException(400, f"Could not link account: {exc}")
    return {"ok": True}


@router.delete("/{player_id}/accounts/{account_id}")
def remove_account(player_id: int, account_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM player_accounts WHERE id = ? AND player_id = ?", (account_id, player_id))
    return {"ok": True}


@router.post("/{player_id}/sync")
async def sync_player_accounts(player_id: int, body: SyncRequest = SyncRequest()):
    with get_db() as conn:
        accounts = [
            dict(a) for a in conn.execute(
                "SELECT * FROM player_accounts WHERE player_id = ?", (player_id,)
            ).fetchall()
        ]
    if not accounts:
        raise HTTPException(400, "No linked Chess.com or Lichess accounts found for this player.")

    results = []
    total_new = 0
    for acc in accounts:
        try:
            if acc["platform"] == "chesscom":
                res = await sync_chesscom_account(player_id, acc["username"], sync_mode=body.sync_mode)
                total_new += res.get("imported", 0)
                results.append(res)
            elif acc["platform"] == "lichess":
                res = await sync_lichess_account(player_id, acc["username"], sync_mode=body.sync_mode)
                total_new += res.get("imported", 0)
                results.append(res)
        except Exception as exc:
            results.append({"platform": acc["platform"], "username": acc["username"], "error": str(exc)})

    settings = load_settings()
    should_analyze = body.auto_analyze if body.auto_analyze is not None else bool(settings.get("auto_analyze_on_sync", True))
    queue_started = False
    if should_analyze:
        st = analysis_queue.start(player_id=player_id, depth=int(settings.get("stockfish_bg_depth", 12)))
        queue_started = st.get("running", False)

    return {
        "player_id": player_id,
        "sync_mode": body.sync_mode,
        "total_new_games": total_new,
        "queue_started": queue_started,
        "results": results,
    }
