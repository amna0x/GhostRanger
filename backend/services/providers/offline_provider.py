from typing import Any

from .provider_base import ProviderBase


class OfflineProvider(ProviderBase):
    @property
    def name(self) -> str:
        return "offline"

    @property
    def model_name(self) -> str:
        return "static-templates"

    def is_configured(self) -> bool:
        return True

    def probe(self) -> dict[str, Any]:
        return {
            "ok": True,
            "provider": self.name,
            "model": self.model_name,
            "latency_ms": 0,
            "sample": "Offline provider active.",
        }

    @staticmethod
    def _t(tone: str, simple: str, pro: str) -> str:
        return simple if tone == "simple" else pro

    def generate(
        self,
        system_prompt: str,
        context_prompt: str,
        history: list[dict[str, str]],
        message: str,
        retries: int = 1,
    ) -> str:
        import json

        try:
            ctx = json.loads(context_prompt)
        except Exception:
            ctx = {}

        text = (message or "").strip().lower()
        if "project-aware chat assistant" in system_prompt.lower():
            return self._chat_response(text, message)

        tone = "pro" if "soc analyst" in system_prompt.lower() else "simple"
        trust = ctx.get("trust") or {}
        alerts = ctx.get("latest_alerts") or []
        events = ctx.get("event_logs") or []
        summary = ctx.get("session_summary") or {}
        chains = ctx.get("attack_chains") or []
        latest = alerts[0] if alerts else {}

        if not alerts and not events and not summary.get("total_events"):
            return self._t(
                tone,
                simple="No telemetry is available yet. Start the simulation or live monitoring, and I will explain what appears.",
                pro="SOC empty state: no alerts, event logs, or telemetry-backed activity are present in the current dashboard context.",
            )

        if any(k in text for k in ("summary", "incident", "what happen", "explain everything", "report")):
            users_impacted = summary.get("users_impacted", [])
            return self._t(
                tone,
                simple=(
                    f"The current view shows {summary.get('total_events', len(events))} event(s). "
                    f"{summary.get('critical_events', 0)} are critical. "
                    f"{len(users_impacted)} profile(s) are involved: {', '.join(users_impacted[:5]) or 'none'}."
                ),
                pro=(
                    f"Incident summary: events={summary.get('total_events', len(events))}, "
                    f"critical={summary.get('critical_events', 0)}, alerts={summary.get('alert_count', len(alerts))}, "
                    f"users={', '.join(users_impacted[:6]) or 'n/a'}. "
                    "Containment priority: critical profiles first, then verify endpoint and firewall state."
                ),
            )

        if "trust" in text or "score" in text or "collapse" in text:
            user = trust.get("focus_user", "selected profile")
            score = trust.get("trust_score", 100)
            return self._t(
                tone,
                simple=(
                    f"The trust score for {user} is {score}. "
                    "It drops when suspicious behavior stacks up, and it recovers when activity looks normal."
                ),
                pro=(
                    f"Trust({user})={score}. Enterprise mode dampens minor infractions; demo and real-time modes "
                    "use the standard faster response. Critical findings still apply immediate pressure."
                ),
            )

        if "alert" in text or "critical" in text or "suspicious" in text:
            return self._t(
                tone,
                simple=(
                    f"The latest alert is for {latest.get('user_id', 'a profile')} and is marked "
                    f"{latest.get('status', 'unclear')}. Reason: {(latest.get('reasons') or ['none'])[0]}."
                ),
                pro=(
                    f"Latest alert {latest.get('event_id', '?')} status={latest.get('status', '?')} "
                    f"severity={latest.get('severity', '?')} trust={latest.get('trust_score', '?')} "
                    f"confidence={latest.get('confidence', '?')}%. "
                    f"Top reason: {(latest.get('reasons') or ['n/a'])[0]}. "
                    f"Mitigation: {latest.get('suggested_mitigation', 'monitor')}."
                ),
            )

        if "chain" in text or "correlat" in text or "attack" in text:
            if not chains:
                return self._t(
                    tone,
                    simple="No connected attack pattern is visible in the current dashboard context.",
                    pro="No correlated attack chains are present in the current context window.",
                )
            head = chains[0]
            return self._t(
                tone,
                simple=f"The visible pattern is '{head.get('name')}' from {head.get('user_id')}. {head.get('explanation')}",
                pro=(
                    f"Active chain {head.get('name')} user={head.get('user_id')} severity={head.get('severity')}. "
                    f"Tags: {', '.join(head.get('tags', []))}. {head.get('explanation')}"
                ),
            )

        if "firewall" in text:
            return self._t(
                tone,
                simple="Firewall changes are serious because they can expose the system to unwanted traffic.",
                pro="Firewall edits map to firewall-modification findings. Restore baseline policy and preserve audit logs.",
            )

        return self._t(
            tone,
            simple="I can explain the trust score, latest alert, visible event logs, or attack chains.",
            pro="Topics available: trust, alerts, event logs, correlation chains, mitigations, telemetry health.",
        )

    @staticmethod
    def _chat_response(text: str, original: str) -> str:
        if text in {"hi", "hello", "hey", "hiya", "yo"}:
            return "Hey. I can help explain GhostRanger, the dashboard, trust scores, alerts, simulations, or SOC actions."
        compact = text.replace(" ", "")
        if compact in {"whats5+5", "what's5+5", "5+5"}:
            return "10"
        if "joke" in text:
            return "GhostRanger joke: a trust score walked into a SOC and immediately got monitored."
        if "sucks" in text or "bad" in text or "wrong" in text:
            return (
                "I get it. Ask the same thing in plain words, and I will answer around the current "
                "GhostRanger screen instead of giving a generic reply."
            )
        if text.startswith(("what is ", "what's ", "whats ")):
            return (
                "If you mean GhostRanger: it detects insider-threat behavior by watching actions, "
                "scoring anomalies, and turning that into a trust score with reasons."
            )
        return (
            "I can help with this project: explain what happened, why trust changed, whether a user is risky, "
            "or what action the SOC should take next."
        ) if original.strip() else "How can I help with GhostRanger?"
