import json
from typing import Optional
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from database import get_db
from services.pgn_importer import import_pgn_text

router = APIRouter(prefix="/api/games", tags=["games"])


class PgnImportRequest(BaseModel):
    pgn_text: str
    assign_player_id: Optional[int] = None
    assign_side: str = "auto"
    source: str = "pgn"


class ReassignPlayerRequest(BaseModel):
    white_player_id: Optional[int] = None
    black_player_id: Optional[int] = None


@router.get("")
def list_games(
    player_id: Optional[int] = None,
    eco: Optional[str] = None,
    analyzed: Optional[int] = None,
    search: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
):
    where = "WHERE 1=1"
    params: list = []
    if player_id is not None:
        where += " AND (g.white_player_id = ? OR g.black_player_id = ?)"
        params.extend([player_id, player_id])
    if eco:
        where += " AND g.eco LIKE ?"
        params.append(f"{eco}%")
    if analyzed is not None:
        where += " AND g.analyzed = ?"
        params.append(analyzed)
    if search:
        q = f"%{search.lower()}%"
        where += " AND (lower(g.white_name) LIKE ? OR lower(g.black_name) LIKE ? OR lower(g.opening_name) LIKE ? OR lower(g.eco) LIKE ?)"
        params.extend([q, q, q, q])

    sql = f'''
        SELECT g.id, g.source, g.date_played, g.time_control, g.time_class, g.result,
               g.white_name, g.black_name, g.white_elo, g.black_elo,
               g.white_player_id, g.black_player_id, g.eco, g.opening_name,
               g.total_plies, g.has_clock_data, g.analyzed, g.analysis_depth,
               g.white_accuracy, g.black_accuracy, g.blunders_white, g.blunders_black,
               pw.display_name AS white_player_label, pb.display_name AS black_player_label
        FROM games g
        LEFT JOIN players pw ON g.white_player_id = pw.id
        LEFT JOIN players pb ON g.black_player_id = pb.id
        {where}
        ORDER BY g.date_played DESC, g.id DESC
        LIMIT ? OFFSET ?
    '''
    count_sql = f"SELECT COUNT(*) AS c FROM games g {where}"

    with get_db() as conn:
        total = conn.execute(count_sql, params).fetchone()["c"]
        rows = [dict(r) for r in conn.execute(sql, [*params, limit, offset]).fetchall()]
    return {"items": rows, "total": total, "limit": limit, "offset": offset}


@router.post("/import/pgn")
def import_pgn(body: PgnImportRequest):
    if not body.pgn_text.strip():
        raise HTTPException(400, "PGN text is empty")
    return import_pgn_text(
        body.pgn_text,
        source=body.source,
        assign_player_id=body.assign_player_id,
        assign_side=body.assign_side,
    )


@router.post("/import/file")
async def import_pgn_file(
    file: UploadFile = File(...),
    assign_player_id: Optional[int] = Form(None),
    assign_side: str = Form("auto"),
):
    raw = (await file.read()).decode("utf-8", errors="replace")
    return import_pgn_text(raw, source="pgn_file", assign_player_id=assign_player_id, assign_side=assign_side)


@router.get("/{game_id}")
def get_game(game_id: int):
    with get_db() as conn:
        game = conn.execute("SELECT * FROM games WHERE id = ?", (game_id,)).fetchone()
        if not game:
            raise HTTPException(404, "Game not found")
        moves = [dict(r) for r in conn.execute("SELECT * FROM game_moves WHERE game_id = ? ORDER BY ply ASC", (game_id,)).fetchall()]
        for m in moves:
            try:
                m["pv"] = json.loads(m.get("pv_json") or "[]")
            except Exception:
                m["pv"] = []
    return {"game": dict(game), "moves": moves}


@router.patch("/{game_id}/players")
def reassign_game_players(game_id: int, body: ReassignPlayerRequest):
    with get_db() as conn:
        conn.execute(
            "UPDATE games SET white_player_id = ?, black_player_id = ? WHERE id = ?",
            (body.white_player_id, body.black_player_id, game_id),
        )
    return {"ok": True}


@router.delete("/{game_id}")
def delete_game(game_id: int):
    with get_db() as conn:
        conn.execute("DELETE FROM games WHERE id = ?", (game_id,))
    return {"ok": True}
