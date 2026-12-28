from typing import Dict, List, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from config import is_masked_key, load_settings, public_settings, save_settings, validate_stockfish_path
from services.stockfish_service import stockfish_service

router = APIRouter(prefix="/api/settings", tags=["settings"])


class FleetItem(BaseModel):
    id: str
    provider: str
    model: str
    label: str
    tier: str = "cloud_free"
    enabled: bool = True


class SettingsUpdate(BaseModel):
    stockfish_path: Optional[str] = None
    stockfish_threads: Optional[int] = Field(default=None, ge=1, le=64)
    stockfish_hash_mb: Optional[int] = Field(default=None, ge=16, le=4096)
    stockfish_default_depth: Optional[int] = Field(default=None, ge=6, le=26)
    stockfish_bg_depth: Optional[int] = Field(default=None, ge=6, le=20)
    stockfish_multipv: Optional[int] = Field(default=None, ge=1, le=5)
    auto_analyze_on_sync: Optional[bool] = None
    polyglot_book_path: Optional[str] = None
    lichess_explorer_enabled: Optional[bool] = None
    api_keys: Optional[Dict[str, str]] = None
    ollama_base_url: Optional[str] = None
    selected_model: Optional[str] = None
    fleet: Optional[List[FleetItem]] = None


@router.get("")
def get_settings():
    return public_settings(load_settings())


@router.put("")
def update_settings(body: SettingsUpdate):
    current = load_settings()
    patch = body.model_dump(exclude_none=True)

    if "stockfish_path" in patch:
        try:
            patch["stockfish_path"] = validate_stockfish_path(patch["stockfish_path"])
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    if "api_keys" in patch:
        merged_keys = dict(current.get("api_keys", {}))
        for k in ("gemini", "groq", "openrouter", "lichess"):
            if k in patch["api_keys"]:
                incoming = (patch["api_keys"][k] or "").strip()
                # Preserve existing key if frontend sent back the masked placeholder
                if not is_masked_key(incoming):
                    merged_keys[k] = incoming
        patch["api_keys"] = merged_keys

    if "fleet" in patch:
        patch["fleet"] = [f.model_dump() if hasattr(f, "model_dump") else f for f in patch["fleet"]]

    merged = {**current, **patch}
    saved = save_settings(merged)

    # Restart interactive Stockfish if engine config changed
    if any(k in patch for k in ("stockfish_path", "stockfish_threads", "stockfish_hash_mb")):
        stockfish_service.close_interactive_engine()

    return public_settings(saved)
