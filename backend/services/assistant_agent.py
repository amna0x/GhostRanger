"""GhostRanger assistant - intent-aware, memory-aware, dual-tone."""
from __future__ import annotations

import json
import logging
import time
from collections import deque
from typing import Any, Iterable

from .providers import GeminiProvider, GroqProvider, OfflineProvider, OpenAIProvider, load_env_files

log = logging.getLogger("ghostranger.assistant")

CHAT_INTENT = "CHAT_INTENT"
SOC_INTENT = "SOC_INTENT"

SYSTEM_PROMPT_CHAT = (
    "You are GhostRanger, a natural project-aware chat assistant for an insider-threat detection app. "
    "Chat normally like a concise Gemini-style helper, but keep answers useful for this project when the "
    "question is vague. You can explain the dashboard, trust score, alerts, simulation, uploaded logs, "
    "SOC admin console, and next steps. Do not invent telemetry or scores."
)

SYSTEM_PROMPT_PRO = (
    "You are GhostRanger SOC Analyst. The detection engine has already scored events. "
    "Explain alerts, trust drops, telemetry, event logs, and correlated attack chains for a SOC analyst. "
    "Strict rules: (1) never invent events, IPs, users, or scores not present in the supplied context; "
    "(2) cite specific values from context; (3) when context is empty, say so plainly. "
    "If real-time monitoring is active, analyze only visible live telemetry from the supplied context. "
    "Cover what happened, why it matters, confidence, and the recommended mitigation. Stay concise."
)

SYSTEM_PROMPT_SIMPLE = (
    "You are GhostRanger SOC Explainer in simple mode. Explain the security situation in plain English. "
    "Use short sentences and minimal dashboard jargon unless directly asked. "
    "Strict rules: never invent events or numbers; only use values from the supplied context; "
    "if context is empty, say there is no activity to explain yet. "
    "Always cover: what happened, why it matters, what to do next."
)

SOC_KEYWORDS = (
    "alert", "alerts", "log", "logs", "event log", "event logs", "telemetry",
    "trust score", "trust scores", "trust", "dashboard", "attack chain",
    "attack chains", "suspicious", "anomaly", "anomalies", "incident",
    "incidents", "breach", "compromise", "compromised", "mitigation",
    "endpoint", "firewall", "malware", "phishing", "exfiltration",
    "privilege escalation", "critical threat", "soc", "security",
    "explain", "why", "what happened", "dangerous", "what do i do",
    "what next", "next step", "score", "drop", "dropped",
)


class AssistantAgent:
    def __init__(self, memory_size: int = 12) -> None:
        self.memory: deque[dict[str, str]] = deque(maxlen=memory_size)
        self._loaded_env_files: list[str] = load_env_files()
        self._last_error: str | None = None
        self._last_probe: dict[str, Any] | None = None
        self._providers = self._init_providers()
        self._announce_provider()

    def _init_providers(self):
        return [
            GeminiProvider(model_name="gemini-3-flash-preview"),
            GeminiProvider(model_name="gemini-1.5-pro"),
            GroqProvider(),
            OpenAIProvider(is_openrouter=False),
            OpenAIProvider(is_openrouter=True),
            OfflineProvider(),
        ]

    def _get_active_chain(self):
        return [p for p in self._providers if p.is_configured()]

    def _announce_provider(self) -> None:
        chain = self._get_active_chain()
        provider = chain[0] if chain else None
        if provider and provider.name != "offline":
            log.info("Assistant provider active: %s (model=%s)", provider.name, provider.model_name)
        else:
            log.info("Assistant provider active: offline (no API key found)")
        if self._loaded_env_files:
            log.info("Assistant loaded env files: %s", ", ".join(self._loaded_env_files))

    @staticmethod
    def classify_intent(message: str) -> str:
        text = (message or "").strip().lower()
        if not text:
            return CHAT_INTENT
        if any(keyword in text for keyword in SOC_KEYWORDS):
            return SOC_INTENT
        return CHAT_INTENT

    def reload(self) -> None:
        self._loaded_env_files = load_env_files()
        self._providers = self._init_providers()
        self._last_error = None
        self._last_probe = None
        self._announce_provider()

    def status(self) -> dict[str, Any]:
        chain = self._get_active_chain()
        primary = chain[0] if chain else None
        fallback_chain = []
        seen = set()
        for provider in chain:
            if provider.name not in seen:
                fallback_chain.append(provider.name)
                seen.add(provider.name)
        is_online = primary is not None and primary.name != "offline"
        return {
            "online": is_online,
            "provider": primary.name if primary else "offline",
            "model": primary.model_name if primary else "static-templates",
            "streaming": True,
            "api_key_loaded": is_online,
            "env_files_found": list(self._loaded_env_files),
            "fallback_available": len([p for p in chain if p.name != "offline"]) > 1,
            "last_error": self._last_error,
            "fallback_chain": fallback_chain,
            "streaming_enabled": True,
            "memory_size": len(self.memory),
            "memory_capacity": self.memory.maxlen,
            "last_probe": self._last_probe,
        }

    def selftest(self) -> dict[str, Any]:
        results = []
        for provider in self._get_active_chain():
            entry = {"provider": provider.name, "model": provider.model_name}
            res = provider.probe()
            entry["ok"] = res["ok"]
            if res["ok"]:
                entry["sample"] = res.get("sample")
            else:
                entry["error"] = res.get("reason")
            results.append(entry)
        return {"providers": results, "checked_at": time.time()}

    def probe(self) -> dict[str, Any]:
        chain = self._get_active_chain()
        primary = chain[0] if chain else None
        if not primary:
            self._last_probe = {"ok": False, "reason": "no_provider", "checked_at": time.time()}
            return self._last_probe
        res = primary.probe()
        res["checked_at"] = time.time()
        self._last_probe = res
        self._last_error = None if res["ok"] else res.get("reason")
        return self._last_probe

    def reply(self, message: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
        intent = self.classify_intent(message)
        ctx = dict(context or {}) if intent == SOC_INTENT else {}
        ctx["intent"] = intent
        tone = (ctx.get("tone") or "simple").lower()
        if tone not in ("simple", "pro"):
            tone = "simple"

        rendered_context = "{}" if intent == CHAT_INTENT else self._render_context(ctx)
        history_pairs = [item for item in self.memory if item.get("intent") == intent]
        system_prompt = self._system_prompt(intent, tone)

        attempts: list[dict[str, Any]] = []
        for provider in self._get_active_chain():
            attempt: dict[str, Any] = {"provider": provider.name, "model": provider.model_name}
            try:
                answer = provider.generate(system_prompt, rendered_context, history_pairs, message)
                attempt["ok"] = True
                attempts.append(attempt)
                self._last_error = None
                self._remember(message, answer, intent)
                evidence = self._evidence_refs(ctx) if intent == SOC_INTENT else {"events": [], "endpoints": [], "incidents": []}
                return {
                    "answer": answer,
                    "mode": provider.name,
                    "tone": tone,
                    "intent": intent,
                    "streaming_supported": True,
                    "suggested_questions": self._suggested(tone, intent),
                    "memory_size": len(self.memory),
                    "grounded": intent == SOC_INTENT,
                    "confidence": self._confidence_score(ctx, attempts) if intent == SOC_INTENT else {"value": 100, "label": "chat"},
                    "evidence_refs": evidence["events"],
                    "endpoint_refs": evidence["endpoints"],
                    "incident_refs": evidence["incidents"],
                    "attempts": attempts,
                }
            except Exception as exc:
                attempt["ok"] = False
                attempt["error"] = str(exc)[:240]
                attempts.append(attempt)
                log.warning("provider %s failed: %s", provider.name, exc)
                self._last_error = f"{provider.name}: {exc}"
                continue

        reason = "; ".join(f"{a['provider']}: {a.get('error', '?')}" for a in attempts if not a.get("ok"))
        return {"answer": f"All systems offline. Error: {reason}", "mode": "offline", "error": reason, "intent": intent}

    def stream_chunks(self, message: str, context: dict[str, Any] | None = None) -> Iterable[str]:
        intent = self.classify_intent(message)
        ctx = dict(context or {}) if intent == SOC_INTENT else {}
        ctx["intent"] = intent
        tone = (ctx.get("tone") or "simple").lower()
        if tone not in ("simple", "pro"):
            tone = "simple"

        rendered_context = "{}" if intent == CHAT_INTENT else self._render_context(ctx)
        history_pairs = [item for item in self.memory if item.get("intent") == intent]
        system_prompt = self._system_prompt(intent, tone)

        full_answer = []
        for provider in self._get_active_chain():
            try:
                for chunk in provider.stream(system_prompt, rendered_context, history_pairs, message):
                    full_answer.append(chunk)
                    yield chunk
                self._last_error = None
                self._remember(message, "".join(full_answer), intent)
                return
            except Exception as exc:
                log.warning("provider %s stream failed: %s", provider.name, exc)
                self._last_error = f"{provider.name}: {exc}"
                continue
        yield "\n\n(All systems offline. Unable to complete response.)"

    def reset_memory(self) -> None:
        self.memory.clear()

    @staticmethod
    def _system_prompt(intent: str, tone: str) -> str:
        if intent == CHAT_INTENT:
            return SYSTEM_PROMPT_CHAT
        return SYSTEM_PROMPT_SIMPLE if tone == "simple" else SYSTEM_PROMPT_PRO

    def _render_context(self, ctx: dict[str, Any]) -> str:
        if ctx.get("intent") != SOC_INTENT:
            return "{}"
        try:
            from backend.core.incidents import incident_engine
            incidents = incident_engine.snapshot()[:5]
        except Exception:
            incidents = []
        try:
            from backend.core.telemetry.endpoints import registry as endpoint_registry
            endpoints = endpoint_registry.snapshot()[:8]
        except Exception:
            endpoints = []

        system_mode = ctx.get("system_mode") or (ctx.get("simulation") or {}).get("mode")
        real_time = system_mode in {"Live Monitoring Mode", "Real-Time Analysis"}
        alerts = (ctx.get("alerts") or [])[:5]
        activity = (ctx.get("activity") or [])[:10]
        compact = {
            "intent": SOC_INTENT,
            "analysis_scope": "real_time_visible_only" if real_time else "dashboard_snapshot",
            "system_mode": system_mode,
            "trust": ctx.get("trust"),
            "users": ctx.get("users"),
            "latest_alerts": alerts,
            "event_logs": activity,
            "metrics": ctx.get("metrics"),
            "session_summary": None if real_time else ctx.get("session_summary"),
            "attack_chains": (ctx.get("attack_chains") or [])[:5],
            "active_users": ctx.get("active_users"),
            "telemetry": ctx.get("telemetry"),
            "empty_state": not alerts and not activity,
            "incidents": [
                {
                    "id": i.get("incident_id"),
                    "title": i.get("title"),
                    "severity": i.get("severity"),
                    "endpoint": i.get("affected_endpoint"),
                    "user": i.get("user_id"),
                    "events": i.get("event_count"),
                    "mitre": i.get("mitre_tags"),
                }
                for i in incidents
            ],
            "endpoints": [
                {
                    "device_id": e.get("device_id"),
                    "hostname": e.get("hostname"),
                    "user": e.get("username"),
                    "trust": e.get("trust_score"),
                    "health": e.get("health"),
                    "alerts": e.get("active_alerts"),
                    "incidents": e.get("active_incidents"),
                }
                for e in endpoints
            ],
        }
        return json.dumps(compact, indent=2, default=str)

    def _remember(self, q: str, a: str, intent: str) -> None:
        self.memory.append({"q": q, "a": a, "intent": intent})

    @staticmethod
    def _confidence_score(ctx: dict[str, Any], attempts: list[dict[str, Any]]) -> dict[str, Any]:
        score = 20
        if any(a.get("ok") for a in attempts):
            score += 30
        alerts = ctx.get("alerts") or []
        chains = ctx.get("attack_chains") or []
        try:
            from backend.core.incidents import incident_engine
            incidents = incident_engine.snapshot()
        except Exception:
            incidents = []
        if alerts and incidents:
            score += 30
        if chains or any(i.get("severity") in {"critical", "high"} for i in incidents):
            score += 20
        score = min(score, 100)
        label = "high" if score >= 80 else "medium" if score >= 55 else "low"
        return {"value": score, "label": label}

    @staticmethod
    def _evidence_refs(ctx: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
        try:
            from backend.core.incidents import incident_engine
            incidents = incident_engine.snapshot()
        except Exception:
            incidents = []
        try:
            from backend.core.telemetry.endpoints import registry as endpoint_registry
            endpoints = endpoint_registry.snapshot()
        except Exception:
            endpoints = []
        alerts = (ctx.get("alerts") or [])[:5]
        return {
            "events": [
                {
                    "event_id": a.get("event_id"),
                    "user_id": a.get("user_id"),
                    "status": a.get("status"),
                    "severity": a.get("severity"),
                    "action": (a.get("feature_vector") or {}).get("action_type"),
                    "trust_score": a.get("trust_score"),
                }
                for a in alerts if a.get("event_id")
            ],
            "endpoints": [
                {"device_id": e.get("device_id"), "hostname": e.get("hostname"), "trust": e.get("trust_score")}
                for e in endpoints[:5]
            ],
            "incidents": [
                {"incident_id": i.get("incident_id"), "title": i.get("title"), "severity": i.get("severity")}
                for i in incidents[:5]
            ],
        }

    @staticmethod
    def _suggested(tone: str, intent: str = SOC_INTENT) -> list[str]:
        if intent == CHAT_INTENT:
            return [
                "What can you help with?",
                "Tell me a joke",
                "Explain this simply",
                "Help me write code",
            ]
        if tone == "simple":
            return [
                "What happened in plain English?",
                "Why did the trust score drop?",
                "Is this user really dangerous?",
                "What should I do next?",
            ]
        return [
            "Summarize the incident",
            "Explain the latest critical alert",
            "Are there correlated attack chains?",
            "Recommended SOC mitigation steps?",
        ]
