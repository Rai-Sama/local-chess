from fastapi import APIRouter, HTTPException
from services.ml_insights import compute_player_insights

router = APIRouter(prefix="/api/insights", tags=["insights"])


@router.get("/{player_id}")
def get_insights(
    player_id: int,
    time_class: str = "all",
    include_unknown: bool = False,
    date_range: str = "all",
    account: str = "all",
):
    try:
        return compute_player_insights(
            player_id,
            time_class=time_class,
            include_unknown=include_unknown,
            date_range=date_range,
            account_filter=account,
        )
    except ValueError as exc:
        raise HTTPException(404, str(exc))
    except Exception as exc:
        raise HTTPException(500, str(exc))
