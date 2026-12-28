import json
import os
import shutil
from pathlib import Path
from typing import Any, Dict, List

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "chess_coach.db"
SETTINGS_PATH = DATA_DIR / "settings.json"
ECO_PATH = DATA_DIR / "eco_openings.json"

MASK_PREFIX = "••••••••"

DEFAULT_FLEET: List[Dict[str, Any]] = [
    {
        "id": "gemini:gemini-3.5-flash-lite",
        "provider": "gemini",
        "model": "gemini-3.5-flash-lite",
        "label": "Gemini 3.5 Flash-Lite (Fastest Free)",
        "tier": "cloud_free",
        "enabled": True,
    },
    {
        "id": "gemini:gemini-helium",
        "provider": "gemini",
        "model": "gemini-helium",
        "label": "Gemini Helium (Smart & Fast Free)",
        "tier": "cloud_free",
        "enabled": True,
    },
    {
        "id": "gemini:gemini-3.8-flash",
        "provider": "gemini",
        "model": "gemini-3.8-flash",
        "label": "Gemini 3.8 Flash (Free Tier)",
        "tier": "cloud_free",
        "enabled": True,
    },
    {
        "id": "groq:openai/gpt-oss-120b",
        "provider": "groq",
        "model": "openai/gpt-oss-120b",
        "label": "Groq GPT-OSS 120B (Free Tier)",
        "tier": "cloud_free",
        "enabled": True,
    },
    {
        "id": "groq:qwen/qwen3.8-27b",
        "provider": "groq",
        "model": "qwen/qwen3.8-27b",
        "label": "Groq Qwen 3.8 27B (Free Tier)",
        "tier": "cloud_free",
        "enabled": True,
    },
    {
        "id": "groq:openai/gpt-oss-20b",
        "provider": "groq",
        "model": "openai/gpt-oss-20b",
        "label": "Groq GPT-OSS 20B Fast (Free Tier)",
        "tier": "cloud_free",
        "enabled": True,
    },
    {
        "id": "openrouter:openrouter/free",
        "provider": "openrouter",
        "model": "openrouter/free",
        "label": "OpenRouter Free Auto-Router",
        "tier": "cloud_free",
        "enabled": True,
    },
    {
        "id": "openrouter:google/gemma-4-31b-it:free",
        "provider": "openrouter",
        "model": "google/gemma-4-31b-it:free",
        "label": "OpenRouter Gemma 4 31B (Free)",
        "tier": "cloud_free",
        "enabled": True,
    },
    {
        "id": "ollama:qwen2.5:7b",
        "provider": "ollama",
        "model": "qwen2.5:7b",
        "label": "Ollama Local (Last Fallback)",
        "tier": "local",
        "enabled": True,
    },
]


def mask_api_key(key: str) -> str:
    k = (key or "").strip()
    if not k:
        return ""
    if len(k) <= 4:
        return MASK_PREFIX
    return f"{MASK_PREFIX}{k[-4:]}"


def is_masked_key(val: str) -> bool:
    return (val or "").startswith(MASK_PREFIX)


def validate_stockfish_path(path_str: str) -> str:
    p = (path_str or "").strip()
    if not p:
        return detect_stockfish()
    resolved = Path(p).expanduser().resolve()
    name_l = resolved.name.lower()
    if "stockfish" not in name_l:
        raise ValueError("stockfish_path must point to a Stockfish binary (filename must contain 'stockfish').")
    if resolved.exists() and not resolved.is_file():
        raise ValueError("stockfish_path must be a file, not a directory.")
    return str(resolved)


def detect_stockfish() -> str:
    env_path = os.getenv("STOCKFISH_PATH", "").strip()
    if env_path and os.path.isfile(env_path):
        return env_path
    local_bin = BASE_DIR.parent / "bin" / "stockfish"
    if local_bin.is_file():
        return str(local_bin)
    for cand in ["stockfish", "/usr/games/stockfish", "/usr/bin/stockfish", "/usr/local/bin/stockfish"]:
        found = shutil.which(cand) if not cand.startswith("/") else (cand if os.path.isfile(cand) else None)
        if found:
            return found
    return str(local_bin)


def _env_api_keys() -> Dict[str, str]:
    return {
        "gemini": os.getenv("GEMINI_API_KEY", "").strip(),
        "groq": os.getenv("GROQ_API_KEY", "").strip(),
        "openrouter": os.getenv("OPENROUTER_API_KEY", "").strip(),
        "lichess": os.getenv("LICHESS_API_TOKEN", "").strip(),
    }


def default_settings() -> Dict[str, Any]:
    return {
        "stockfish_path": detect_stockfish(),
        "stockfish_threads": max(1, (os.cpu_count() or 4) // 2),
        "stockfish_hash_mb": 256,
        "stockfish_default_depth": 16,
        "stockfish_bg_depth": 12,
        "stockfish_multipv": 3,
        "auto_analyze_on_sync": True,
        "polyglot_book_path": "",
        "lichess_explorer_enabled": True,
        "api_keys": _env_api_keys(),
        "ollama_base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        "selected_model": "auto",
        "fleet": DEFAULT_FLEET,
    }


def load_settings() -> Dict[str, Any]:
    defaults = default_settings()
    env_keys = _env_api_keys()
    if not SETTINGS_PATH.exists():
        save_settings(defaults)
        return defaults
    try:
        saved = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        merged = {**defaults, **saved}
        saved_keys = saved.get("api_keys", {}) or {}
        merged["api_keys"] = {
            k: (saved_keys.get(k) or "").strip() or env_keys.get(k, "")
            for k in ("gemini", "groq", "openrouter", "lichess")
        }
        if not merged.get("fleet"):
            merged["fleet"] = defaults["fleet"]
        if not merged.get("stockfish_path"):
            merged["stockfish_path"] = detect_stockfish()
        return merged
    except Exception:
        return defaults


def public_settings(raw: Dict[str, Any]) -> Dict[str, Any]:
    '''Return settings with API keys masked for safe frontend display.'''
    out = dict(raw)
    keys = raw.get("api_keys", {}) or {}
    out["api_keys"] = {k: mask_api_key(keys.get(k, "")) for k in ("gemini", "groq", "openrouter", "lichess")}
    return out


def save_settings(data: Dict[str, Any]) -> Dict[str, Any]:
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return data
