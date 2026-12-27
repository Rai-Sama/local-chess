from fastapi import APIRouter, HTTPException
from services.ml_insights import compute_player_insights

router = APIRouter(prefix="/api/insights", tags=["insights"])


@router.get("/{player_id}")
def get_insights(player_id: int):
    try:
        return compute_player_insights(player_id)
    except ValueError as exc:
        raise HTTPException(404, str(exc))
    except Exception as exc:
        raise HTTPException(500, str(exc))
