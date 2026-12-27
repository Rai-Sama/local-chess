from fastapi import APIRouter
from services.opening_service import opening_service

router = APIRouter(prefix="/api/openings", tags=["openings"])


@router.get("/catalog")
def catalog(q: str = ""):
    return opening_service.list_catalog(q)


@router.get("/explore")
async def explore(
    fen: str,
    database: str = "lichess",
    ratings: str = "1600,1800,2000,2200",
    speeds: str = "blitz,rapid,classical",
):
    return await opening_service.get_explorer_data(fen, database=database, ratings=ratings, speeds=speeds)
