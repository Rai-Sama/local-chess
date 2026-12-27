from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from database import get_db
from services.pgn_importer import sync_chesscom_account, sync_lichess_account

router = APIRouter(prefix="/api/players", tags=["players"])


class PlayerCreate(BaseModel):
    display_name: str
    notes: str = ""


class AccountLink(BaseModel):
    platform: str  # chesscom | lichess | otb | other
    username: str


class SyncRequest(BaseModel):
    max_months: int = 12
    max_lichess_games: int = 200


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
            cnt = conn.execute(
                "SELECT COUNT(*) AS c FROM games WHERE white_player_id = ? OR black_player_id = ?",
                (p["id"], p["id"]),
            ).fetchone()["c"]
            p["game_count"] = cnt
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
            # Also retroactively link any existing games matching display_name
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
            # Retroactively map existing games played under this username to this player
            conn.execute(
                "UPDATE games SET white_player_id = ? WHERE lower(white_name) = lower(?)",
                (player_id, username),
            )
            conn.execute(
                "UPDATE games SET black_player_id = ? WHERE lower(black_name) = lower(?)",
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
    for acc in accounts:
        try:
            if acc["platform"] == "chesscom":
                res = await sync_chesscom_account(player_id, acc["username"], max_months=body.max_months)
                results.append(res)
            elif acc["platform"] == "lichess":
                res = await sync_lichess_account(player_id, acc["username"], max_games=body.max_lichess_games)
                results.append(res)
        except Exception as exc:
            results.append({"platform": acc["platform"], "username": acc["username"], "error": str(exc)})
    return {"player_id": player_id, "results": results}
