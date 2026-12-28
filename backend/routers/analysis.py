from typing import List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from services.analysis_queue import analysis_queue
from services.stockfish_service import stockfish_service

router = APIRouter(prefix="/api/analysis", tags=["analysis"])


class PositionRequest(BaseModel):
    fen: str
    depth: Optional[int] = None
    multipv: Optional[int] = None


class BatchAnalyzeRequest(BaseModel):
    game_ids: List[int]
    depth: Optional[int] = 12


class QueueStartRequest(BaseModel):
    player_id: Optional[int] = None
    depth: Optional[int] = None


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
def analyze_game(game_id: int, depth: Optional[int] = 16):
    try:
        return stockfish_service.analyze_game(game_id, depth=depth, multipv=2)
    except Exception as exc:
        raise HTTPException(500, str(exc))


@router.post("/batch")
def batch_analyze(body: BatchAnalyzeRequest):
    results = []
    engine = None
    try:
        engine = stockfish_service.open_engine()
        for gid in body.game_ids[:20]:
            try:
                results.append(stockfish_service.analyze_game(gid, depth=body.depth, engine=engine, multipv=1))
            except Exception as exc:
                results.append({"game_id": gid, "error": str(exc)})
                # Recycle engine if it crashed on this game
                try:
                    engine.quit()
                except Exception:
                    pass
                engine = stockfish_service.open_engine()
    finally:
        if engine is not None:
            try:
                engine.quit()
            except Exception:
                pass
    return {"analyzed": len(results), "results": results}


@router.get("/queue/status")
def queue_status():
    return analysis_queue.status()


@router.post("/queue/start")
def queue_start(body: QueueStartRequest = QueueStartRequest()):
    return analysis_queue.start(player_id=body.player_id, depth=body.depth)


@router.post("/queue/pause")
def queue_pause():
    return analysis_queue.pause()


@router.post("/queue/resume")
def queue_resume():
    return analysis_queue.resume()


@router.post("/queue/stop")
def queue_stop():
    return analysis_queue.stop()
