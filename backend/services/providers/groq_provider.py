import json
import logging
import os
import time
import urllib.error
import urllib.request
from typing import Any

from .provider_base import ProviderBase

log = logging.getLogger("ghostranger.groq")


class GroqProvider(ProviderBase):
    def __init__(self):
        self._key = os.getenv("GROQ_API_KEY")
        self._url = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1/chat/completions")
        self._model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")

    @property
    def name(self) -> str:
        return "groq"

    @property
    def model_name(self) -> str:
        return self._model

    def is_configured(self) -> bool:
        return bool(self._key)

    def probe(self) -> dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "reason": "GROQ_API_KEY missing"}
        try:
            start_time = time.time()
            res = self.generate("ping", "{}", [], "ping")
            latency_ms = int((time.time() - start_time) * 1000)
            return {"ok": True, "provider": self.name, "model": self.model_name, "latency_ms": latency_ms, "sample": res[:80]}
        except Exception as exc:
            return {"ok": False, "provider": self.name, "reason": str(exc)}

    def generate(self, system_prompt: str, context_prompt: str, history: list[dict[str, str]], message: str, retries: int = 1) -> str:
        if not self._key:
            raise RuntimeError("GROQ_API_KEY not found in environment.")

        messages = [{"role": "system", "content": system_prompt}]
        if context_prompt and context_prompt.strip() != "{}":
            messages.append({"role": "system", "content": f"DASHBOARD CONTEXT (authoritative - do not contradict):\n{context_prompt}"})
        for entry in history[-6:]:
            messages.append({"role": "user", "content": entry["q"]})
            messages.append({"role": "assistant", "content": entry["a"]})
        messages.append({"role": "user", "content": message})

        payload = {
            "model": self._model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 480,
        }
        req = urllib.request.Request(
            self._url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": "Mozilla/5.0 (GhostRanger/3.0; +https://ghostranger.local) Python/urllib",
                "HTTP-Referer": "http://localhost:5173",
                "X-Title": "GhostRanger",
            },
            method="POST",
        )

        last_exc = None
        for attempt in range(retries + 1):
            try:
                with urllib.request.urlopen(req, timeout=20) as res:
                    data = json.loads(res.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"].strip()
            except urllib.error.HTTPError as exc:
                body = ""
                try:
                    body = exc.read().decode("utf-8", errors="ignore")[:300]
                except Exception:
                    pass
                last_exc = RuntimeError(f"HTTP {exc.code} from {self.name}: {body or exc.reason}")
                if exc.code in (429, 500, 502, 503, 504) and attempt < retries:
                    time.sleep(0.6 * (attempt + 1))
                    continue
                raise last_exc from exc
            except urllib.error.URLError as exc:
                last_exc = RuntimeError(f"Network error to {self.name}: {exc.reason}")
                if attempt < retries:
                    time.sleep(0.6 * (attempt + 1))
                    continue
                raise last_exc from exc

        raise last_exc
