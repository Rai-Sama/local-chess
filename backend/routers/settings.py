from typing import Any, Dict
from fastapi import APIRouter
from config import load_settings, save_settings

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("")
def get_settings():
    return load_settings()


@router.put("")
def update_settings(body: Dict[str, Any]):
    current = load_settings()
    merged = {**current, **body}
    if "api_keys" in body:
        merged["api_keys"] = {**current.get("api_keys", {}), **body["api_keys"]}
    return save_settings(merged)
