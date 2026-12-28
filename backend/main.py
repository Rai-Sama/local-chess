from contextlib import asynccontextmanager
from pathlib import Path
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from database import init_db
from routers import ai, analysis, games, insights, openings, players, settings
from services.analysis_queue import analysis_queue
from services.llm_fleet import llm_fleet
from services.stockfish_service import stockfish_service

init_db()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    analysis_queue.stop()
    stockfish_service.close_interactive_engine()
    await llm_fleet.aclose()


app = FastAPI(title="Local Chess Coach & Analyzer", version="4.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8000",
        "http://localhost:8000",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(players.router)
app.include_router(games.router)
app.include_router(analysis.router)
app.include_router(openings.router)
app.include_router(insights.router)
app.include_router(ai.router)
app.include_router(settings.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}


FRONTEND_DIST = (Path(__file__).resolve().parent.parent / "frontend" / "dist").resolve()
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API endpoint not found")
        target = (FRONTEND_DIST / full_path).resolve()
        if not target.is_relative_to(FRONTEND_DIST):
            raise HTTPException(status_code=403, detail="Forbidden path")
        if target.is_file():
            return FileResponse(target)
        return FileResponse(FRONTEND_DIST / "index.html")
