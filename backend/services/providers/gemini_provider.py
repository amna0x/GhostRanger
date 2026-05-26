import logging
import os
import time
from typing import Any, Iterable

from .provider_base import ProviderBase

log = logging.getLogger("ghostranger.gemini")


class GeminiProvider(ProviderBase):
    def __init__(self, model_name: str = "gemini-3-flash-preview"):
        self._model_name = model_name
        self._key = os.getenv("GEMINI_API_KEY")
        self._model = None
        self._initialized = False

    @property
    def name(self) -> str:
        return "gemini"

    @property
    def model_name(self) -> str:
        return self._model_name

    def is_configured(self) -> bool:
        return bool(self._key)

    def _init_client(self):
        if self._initialized:
            return
        if not self._key:
            raise RuntimeError("GEMINI_API_KEY not found in environment.")
        try:
            import google.generativeai as genai
            genai.configure(api_key=self._key)
            self._model = genai.GenerativeModel(
                model_name=self._model_name,
                generation_config=genai.GenerationConfig(
                    temperature=0.2,
                    max_output_tokens=4096,
                ),
            )
            self._initialized = True
        except ImportError:
            raise RuntimeError("google-generativeai SDK is not installed.")
        except Exception as exc:
            raise RuntimeError(f"Failed to initialize Gemini SDK: {exc}")

    def _map_error(self, exc: Exception) -> Exception:
        err_str = str(exc).lower()
        if "api key" in err_str or "auth" in err_str or "403" in err_str:
            return RuntimeError("Authentication failed: Invalid Gemini API key.")
        if "quota" in err_str or "429" in err_str or "exhausted" in err_str:
            return RuntimeError(f"Rate limited or quota exceeded for {self._model_name}.")
        if "network" in err_str or "timeout" in err_str:
            return RuntimeError("Network timeout reaching Gemini API.")
        if "not found" in err_str or "404" in err_str:
            return RuntimeError(f"Model {self._model_name} not found or access denied.")
        return RuntimeError(f"Gemini API error: {exc}")

    def probe(self) -> dict[str, Any]:
        if not self.is_configured():
            return {"ok": False, "reason": "GEMINI_API_KEY missing"}
        try:
            self._init_client()
            start_time = time.time()
            response = self._model.generate_content("ping")
            latency_ms = int((time.time() - start_time) * 1000)
            return {
                "ok": True,
                "provider": self.name,
                "model": self.model_name,
                "latency_ms": latency_ms,
                "sample": response.text[:80],
            }
        except Exception as exc:
            return {"ok": False, "provider": self.name, "reason": str(self._map_error(exc))}

    def _build_contents(self, system_prompt: str, context_prompt: str, history: list[dict[str, str]], message: str) -> list[dict]:
        contents = []
        combined_sys = system_prompt
        if context_prompt and context_prompt.strip() != "{}":
            combined_sys = f"{system_prompt}\n\nDASHBOARD CONTEXT (authoritative - do not contradict):\n{context_prompt}"

        first_user = True
        for entry in history[-6:]:
            if first_user:
                contents.append({"role": "user", "parts": [f"{combined_sys}\n\n{entry['q']}"]})
                first_user = False
            else:
                contents.append({"role": "user", "parts": [entry["q"]]})
            contents.append({"role": "model", "parts": [entry["a"]]})

        if first_user:
            contents.append({"role": "user", "parts": [f"{combined_sys}\n\n{message}"]})
        else:
            contents.append({"role": "user", "parts": [message]})
        return contents

    def generate(self, system_prompt: str, context_prompt: str, history: list[dict[str, str]], message: str, retries: int = 1) -> str:
        self._init_client()
        contents = self._build_contents(system_prompt, context_prompt, history, message)
        last_exc = None
        for attempt in range(retries + 1):
            try:
                response = self._model.generate_content(contents)
                try:
                    text = response.text
                except Exception:
                    parts = []
                    for cand in getattr(response, "candidates", []) or []:
                        for part in getattr(getattr(cand, "content", None), "parts", []) or []:
                            txt = getattr(part, "text", None)
                            if txt:
                                parts.append(txt)
                    text = "".join(parts)
                if not text:
                    finish = None
                    cands = getattr(response, "candidates", None) or []
                    if cands:
                        finish = getattr(cands[0], "finish_reason", None)
                    raise RuntimeError(f"Empty Gemini response (finish_reason={finish}).")
                return text.strip()
            except Exception as exc:
                mapped = self._map_error(exc)
                last_exc = mapped
                if ("Rate limited" in str(mapped) or "Network timeout" in str(mapped)) and attempt < retries:
                    time.sleep(1.0 * (attempt + 1))
                    continue
                raise mapped
        raise last_exc

    def stream(self, system_prompt: str, context_prompt: str, history: list[dict[str, str]], message: str, retries: int = 1) -> Iterable[str]:
        self._init_client()
        contents = self._build_contents(system_prompt, context_prompt, history, message)
        last_exc = None
        for attempt in range(retries + 1):
            try:
                response = self._model.generate_content(contents, stream=True)
                for chunk in response:
                    yield chunk.text
                return
            except Exception as exc:
                mapped = self._map_error(exc)
                last_exc = mapped
                if ("Rate limited" in str(mapped) or "Network timeout" in str(mapped)) and attempt < retries:
                    time.sleep(1.0 * (attempt + 1))
                    continue
                raise mapped
        raise last_exc
