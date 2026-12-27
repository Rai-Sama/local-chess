import time
from typing import Any, Dict, List, Optional
import httpx
from config import load_settings


class LLMFleetError(Exception):
    pass


class LLMFleet:
    async def list_ollama_models(self, base_url: Optional[str] = None) -> List[str]:
        settings = load_settings()
        url = (base_url or settings.get("ollama_base_url", "http://localhost:11434")).rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                r = await client.get(f"{url}/api/tags")
                if r.status_code == 200:
                    return [m["name"] for m in r.json().get("models", [])]
        except Exception:
            pass
        return []

    async def _call_gemini(self, api_key: str, model: str, messages: List[Dict[str, str]], system: str) -> str:
        if not api_key:
            raise LLMFleetError("GEMINI_API_KEY not configured")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        contents = []
        for m in messages:
            role = "user" if m["role"] == "user" else "model"
            contents.append({"role": role, "parts": [{"text": m["content"]}]})

        gen_cfg: Dict[str, Any] = {"temperature": 0.4, "maxOutputTokens": 2048}
        # Keep thinking fast on Gemini 3/4 models so coaching replies arrive in 2-5s instead of 30s
        if any(k in model for k in ("gemini-4", "gemini-helium", "gemini-3")):
            gen_cfg["thinkingConfig"] = {"thinkingLevel": "minimal" if "lite" in model else "low"}

        payload: Dict[str, Any] = {
            "contents": contents,
            "generationConfig": gen_cfg,
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url, params={"key": api_key}, json=payload)
            if resp.status_code == 400 and "thinkingConfig" in resp.text:
                # Retry cleanly without thinkingConfig if a model doesn't accept thinkingLevel
                payload["generationConfig"].pop("thinkingConfig", None)
                resp = await client.post(url, params={"key": api_key}, json=payload)
            if resp.status_code != 200:
                raise LLMFleetError(f"Gemini HTTP {resp.status_code}: {resp.text[:220]}")
            data = resp.json()
            candidates = data.get("candidates", [])
            if not candidates:
                raise LLMFleetError("Gemini returned no candidates")
            parts = candidates[0].get("content", {}).get("parts", [])
            # Exclude internal thought parts if present
            text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
            if not text:
                raise LLMFleetError("Gemini returned empty text")
            return text

    async def _call_openai_compat(
        self, url: str, api_key: str, model: str, messages: List[Dict[str, str]], system: str, extra_headers: Optional[Dict[str, str]] = None
    ) -> str:
        if not api_key:
            raise LLMFleetError("API key not configured")
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        if extra_headers:
            headers.update(extra_headers)
        full_msgs = ([{"role": "system", "content": system}] if system else []) + messages
        payload = {
            "model": model,
            "messages": full_msgs,
            "temperature": 0.4,
            "max_tokens": 1800,
        }
        async with httpx.AsyncClient(timeout=25.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                raise LLMFleetError(f"HTTP {resp.status_code}: {resp.text[:220]}")
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()

    async def _call_ollama(self, base_url: str, model: str, messages: List[Dict[str, str]], system: str) -> str:
        url = f"{base_url.rstrip('/')}/api/chat"
        full_msgs = ([{"role": "system", "content": system}] if system else []) + messages
        payload = {
            "model": model,
            "messages": full_msgs,
            "stream": False,
        }
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(url, json=payload)
            if resp.status_code != 200:
                raise LLMFleetError(f"Ollama HTTP {resp.status_code}: {resp.text[:220]}")
            data = resp.json()
            return data.get("message", {}).get("content", "").strip()

    async def generate(
        self,
        messages: List[Dict[str, str]],
        system: str = "",
        preferred_model_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        settings = load_settings()
        fleet = settings.get("fleet", [])
        api_keys = settings.get("api_keys", {})
        ollama_url = settings.get("ollama_base_url", "http://localhost:11434")
        selected = preferred_model_id or settings.get("selected_model", "auto")

        candidates: List[Dict[str, Any]] = []
        if selected and selected != "auto":
            pinned = next((f for f in fleet if f["id"] == selected), None)
            if pinned:
                candidates.append(pinned)
            elif ":" in selected:
                prov, mod = selected.split(":", 1)
                candidates.append({"id": selected, "provider": prov, "model": mod, "label": selected, "enabled": True})
            for f in fleet:
                if f.get("enabled", True) and f["id"] != selected:
                    candidates.append(f)
        else:
            candidates = [f for f in fleet if f.get("enabled", True)]

        tried = []
        for idx, item in enumerate(candidates):
            provider = item["provider"]
            model = item["model"]
            t0 = time.perf_counter()
            try:
                if provider == "gemini":
                    text = await self._call_gemini(api_keys.get("gemini", ""), model, messages, system)
                elif provider == "groq":
                    text = await self._call_openai_compat(
                        "https://api.groq.com/openai/v1/chat/completions",
                        api_keys.get("groq", ""),
                        model,
                        messages,
                        system,
                    )
                elif provider == "openrouter":
                    text = await self._call_openai_compat(
                        "https://openrouter.ai/api/v1/chat/completions",
                        api_keys.get("openrouter", ""),
                        model,
                        messages,
                        system,
                        extra_headers={"HTTP-Referer": "http://localhost:8000", "X-Title": "Local Chess Coach"},
                    )
                elif provider == "ollama":
                    text = await self._call_ollama(ollama_url, model, messages, system)
                else:
                    raise LLMFleetError(f"Unknown provider: {provider}")

                latency_ms = int((time.perf_counter() - t0) * 1000)
                return {
                    "text": text,
                    "model_id": item["id"],
                    "provider": provider,
                    "model": model,
                    "label": item.get("label", item["id"]),
                    "was_fallback": idx > 0,
                    "fallback_attempts": tried,
                    "latency_ms": latency_ms,
                }
            except Exception as exc:
                tried.append({"model_id": item["id"], "error": str(exc)[:200]})

        raise LLMFleetError(
            "All models in the fleet failed. Configure at least one API key in Settings or .env, or start Ollama locally. Attempts: "
            + "; ".join(f"{t['model_id']} ({t['error']})" for t in tried)
        )


llm_fleet = LLMFleet()
