from typing import Dict, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from services.ai_agent import coach_player_insights, explain_position_or_move, opening_tutor_chat
from services.llm_fleet import llm_fleet

router = APIRouter(prefix="/api/ai", tags=["ai"])


class ExplainMoveRequest(BaseModel):
    fen: str
    played_move: Optional[str] = None
    question: Optional[str] = None
    model_id: Optional[str] = None
    history: Optional[List[Dict[str, str]]] = None


class PlayerCoachRequest(BaseModel):
    player_id: int
    time_class: str = "all"
    include_unknown: bool = False
    date_range: str = "all"
    account: str = "all"
    question: Optional[str] = None
    model_id: Optional[str] = None
    history: Optional[List[Dict[str, str]]] = None


class OpeningTutorRequest(BaseModel):
    fen: str
    moves_san: List[str] = []
    question: str
    model_id: Optional[str] = None
    history: Optional[List[Dict[str, str]]] = None


@router.get("/ollama/models")
async def ollama_models():
    return {"models": await llm_fleet.list_ollama_models()}


@router.post("/explain")
async def ai_explain(body: ExplainMoveRequest):
    try:
        return await explain_position_or_move(
            fen=body.fen,
            played_move=body.played_move,
            question=body.question,
            model_id=body.model_id,
            history=body.history,
        )
    except Exception as exc:
        raise HTTPException(502, str(exc))


@router.post("/coach-player")
async def ai_coach_player(body: PlayerCoachRequest):
    try:
        return await coach_player_insights(
            player_id=body.player_id,
            time_class=body.time_class,
            include_unknown=body.include_unknown,
            date_range=body.date_range,
            account_filter=body.account,
            question=body.question,
            model_id=body.model_id,
            history=body.history,
        )
    except Exception as exc:
        raise HTTPException(502, str(exc))


@router.post("/opening-tutor")
async def ai_opening_tutor(body: OpeningTutorRequest):
    try:
        return await opening_tutor_chat(
            fen=body.fen,
            moves_san=body.moves_san,
            question=body.question,
            model_id=body.model_id,
            history=body.history,
        )
    except Exception as exc:
        raise HTTPException(502, str(exc))
