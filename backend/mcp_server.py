'''
Standalone Model Context Protocol (MCP) Server for Local Chess Coach.
Run via: python mcp_server.py
Can be inspected with MCP Inspector or connected to any MCP-compatible AI client.
'''
import json
from typing import Optional
from mcp.server.fastmcp import FastMCP
from database import get_db, init_db
from services.ml_insights import compute_player_insights
from services.opening_service import opening_service
from services.stockfish_service import stockfish_service

init_db()
mcp = FastMCP("LocalChessCoach")


@mcp.tool()
def analyze_position(fen: str, depth: int = 16, multipv: int = 3) -> str:
    '''Analyze a chess FEN position locally using Stockfish 19 and return multi-PV lines and evaluations.'''
    result = stockfish_service.analyze_position(fen, depth=depth, multipv=multipv)
    return json.dumps(result, indent=2)


@mcp.tool()
async def get_opening_info(fen: str, database: str = "lichess") -> str:
    '''Look up opening name (ECO), core ideas, and alternative book moves using hybrid local ECO + Lichess Explorer.'''
    result = await opening_service.get_explorer_data(fen, database=database)
    return json.dumps(result, indent=2)


@mcp.tool()
def get_player_insights(player_id: int) -> str:
    '''Run the scikit-learn ML profiler on a player's stored games (playstyle radar, time management, leaks, counters).'''
    result = compute_player_insights(player_id)
    return json.dumps(result, indent=2)


@mcp.tool()
def list_players() -> str:
    '''List all stored players and their linked Chess.com / Lichess accounts.'''
    with get_db() as conn:
        players = [dict(r) for r in conn.execute("SELECT * FROM players ORDER BY display_name").fetchall()]
        for p in players:
            p["accounts"] = [
                dict(a) for a in conn.execute(
                    "SELECT platform, username, last_synced_at FROM player_accounts WHERE player_id = ?", (p["id"],)
                ).fetchall()
            ]
    return json.dumps(players, indent=2)


@mcp.tool()
def search_player_games(
    player_id: int, eco: Optional[str] = None, opponent: Optional[str] = None, limit: int = 20
) -> str:
    '''Search a player's stored games by ECO code or opponent name.'''
    sql = "SELECT id, date_played, white_name, black_name, result, eco, opening_name, white_accuracy, black_accuracy FROM games WHERE (white_player_id = ? OR black_player_id = ?)"
    params: list = [player_id, player_id]
    if eco:
        sql += " AND eco LIKE ?"
        params.append(f"{eco}%")
    if opponent:
        sql += " AND (lower(white_name) LIKE ? OR lower(black_name) LIKE ?)"
        params.extend([f"%{opponent.lower()}%", f"%{opponent.lower()}%"])
    sql += " ORDER BY date_played DESC LIMIT ?"
    params.append(limit)
    with get_db() as conn:
        rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
    return json.dumps(rows, indent=2)


if __name__ == "__main__":
    mcp.run()
