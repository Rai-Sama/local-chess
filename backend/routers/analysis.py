from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from services.stockfish_service import stockfish_service

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


class PositionRequest(BaseModel):
    fen: str
    depth: Optional[int] = None
    multipv: Optional[int] = None


class BatchAnalyzeRequest(BaseModel):
    game_ids: List[int]
    depth: Optional[int] = 14


@router.get("/engine/test")
def test_engine():
    return stockfish_service.test_engine()


@router.post("/position")
def analyze_position(body: PositionRequest):
    try:
        return stockfish_service.analyze_position(body.fen, depth=body.depth, multipv=body.multipv)
    except Exception as exc:
        raise HTTPException(500, str(exc))


@router.post("/game/{game_id}")
def analyze_game(game_id: int, depth: Optional[int] = None):
    try:
        return stockfish_service.analyze_game(game_id, depth=depth)
    except Exception as exc:
        raise HTTPException(500, str(exc))


@router.post("/batch")
def batch_analyze(body: BatchAnalyzeRequest):
    results = []
    for gid in body.game_ids[:20]:
        try:
            results.append(stockfish_service.analyze_game(gid, depth=body.depth))
        except Exception as exc:
            results.append({"game_id": gid, "error": str(exc)})
    return {"analyzed": len(results), "results": results}
