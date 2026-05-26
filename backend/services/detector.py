"""ThreatDetector — orchestrating facade.

Now a thin coordinator that delegates to:
- MLEngine            (Isolation Forest scoring)
- RuleEngine          (deterministic explainable rules)
- TrustEngine         (gradual weighted trust evolution)
- StateManager        (single source of truth for runtime state)
- CorrelationEngine   (multi-step attack-chain detection)

Public API surface preserved so existing routes / frontend keep working.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime
import getpass
import hashlib
import os
import re
import socket
import time
from typing import Any

from backend.config import (
    NORMAL_IP,
    WORK_HOUR_END,
    WORK_HOUR_START,
)
from backend.core.severity import overall_session_rating, resolve_status, serialize_bands
from backend.core.detector.baseline import registry as baseline_registry
from backend.core.incidents.engine import engine as incident_engine
from backend.services.correlation_engine import CorrelationEngine
from backend.services.behavior_profiles import action_expected, normalize_persona
from backend.services.ingestion.suppression import engine as suppression_engine
from backend.services.ml_engine import MLEngine
from backend.services.rule_engine import MITIGATIONS, SYSTEM_AREAS, RuleEngine
from backend.services.state_manager import StateManager
from backend.services.trust_engine import TrustEngine


class ThreatDetector:
    def __init__(self, state: StateManager | None = None, correlation: CorrelationEngine | None = None) -> None:
        self.ml = MLEngine()
        self.rules = RuleEngine()
        self.trust = TrustEngine()
        self.state = state or StateManager()
        self.correlation = correlation or CorrelationEngine()
        self.broadcaster = None  # Optional WSBroker injected by main
        self._event_dedup: dict[tuple[str, str, str], tuple[float, dict[str, Any]]] = {}
        # Wider window so a process spawning every few seconds collapses into
        # a single row instead of bleeding trust each spawn. Critical/high
        # severities bypass the dedup gate so real attacks always land.
        self._dedup_window_sec = 30.0
        # SOC operator identity — actions the analyst takes from their own
        # shell (e.g. `net user demo /add` to set up a demo account) should
        # not bleed trust off them. Detector treats matches as analyst-routine.
        try:
            self._local_operator = (os.environ.get("USERNAME") or getpass.getuser() or "").lower()
        except Exception:
            self._local_operator = ""

    # --- Compatibility shims ---
    @property
    def session_started_at(self) -> str:
        return self.state.session_started_at

    @property
    def user_history(self):
        return self.state.user_history

    @property
    def user_trust(self):
        return self.state.user_trust

    @property
    def user_start_trust(self):
        return self.state.user_start_trust

    @property
    def locked_users(self):
        return self.state.locked_users

    @property
    def alerts(self):
        return self.state.alerts

    @property
    def activity(self):
        return self.state.activity

    @property
    def file_history(self):
        return self.state.file_history

    @property
    def firewall_events(self):
        return self.state.firewall_events

    @property
    def action_counter(self):
        return self.state.action_counter

    # --- Core analyze ---
    def analyze_event(self, event: dict[str, Any]) -> dict[str, Any]:
        # Behavioral danger-rate accounting MUST see every event, including
        # the ones suppression/dedup drop below — otherwise benign volume is
        # invisible and every account looks hostile. Count first.
        _rate_uid = event.get("user_id") or "unknown"
        _rate_action = (event.get("feature_vector") or {}).get("action_type") or event.get("event_type")
        self.trust.note_event(_rate_uid, _rate_action)

        # Phase 6 — drop pure system noise before ML scoring.
        if suppression_engine.should_drop(event):
            return {
                "event_id": event.get("event_id"),
                "suppressed": True,
                "reason": "system_noise",
                "feature_vector": event.get("feature_vector", {}),
                "user_id": event.get("user_id"),
                "device_id": event.get("device_id"),
            }
        vector = event["feature_vector"]
        ml_out = self.ml.score(vector)
        anomaly_score = ml_out["anomaly_score"]
        model_trust = ml_out["model_trust"]

        user_id = event.get("user_id") or "unknown"
        hostname = event.get("hostname") or meta_hostname(event)
        username = event.get("username") or meta_username(event) or user_id
        device_id = event.get("device_id") or meta_device_id(event, hostname, username)
        event_type = event.get("event_type") or vector.get("action_type")
        source = event.get("source") or (event.get("metadata") or {}).get("telemetry_source") or "simulation"
        system_mode = (event.get("metadata") or {}).get("system_mode") or event.get("system_mode") or "Demo Mode"
        # Manual injection — operator clicked "Inject" in the dashboard.
        # These events MUST bypass enterprise damping and the dedup cooldown
        # so the trust gauge actually moves and the analyst sees the impact.
        manual_injection = bool((event.get("metadata") or {}).get("manual_injection"))
        realtime_mode = system_mode == "Real-Time Analysis"
        # Real-Time Analysis is treated as enterprise-damped EXCEPT for
        # manual injections, where the analyst expects the score to move.
        enterprise_mode = (
            not manual_injection
            and system_mode in {
                "Enterprise Simulation",
                "Enterprise Mode",
                "Real-Time Analysis",
            }
        )
        self.state.ensure_user(user_id)
        self._register_added_users(event, hostname)
        recent = self.state.recent_for_user(user_id)
        findings = self.rules.evaluate(event, model_trust, recent)
        findings.sort(key=lambda f: ({"critical": 3, "high": 2, "medium": 1, "low": 0}.get(f.get("severity"), 0), abs(f.get("trust_impact", 0))), reverse=True)
        meta = event.get("metadata") or {}
        from backend.services.rule_engine import SAFE_DEV_ACTIONS
        persona = normalize_persona(meta.get("persona") or event.get("persona"))
        action = vector.get("action_type")
        role_expected = action_expected(persona, action, meta.get("reputation"))
        # Phase 4 — feed the per-endpoint baseline. Use it as a third path
        # to is_safe_dev so genuinely routine activity stops bleeding trust.
        baseline = baseline_registry.observe(event)
        within_baseline = bool(baseline and baseline.is_within_baseline(event))
        # Hard rule: any high/critical rule finding overrides is_safe_dev.
        # Without this, encoded PowerShell on a developer host gets damped
        # to ~0 trust impact and the analyst sees no movement.
        has_serious_finding = any(
            (f.get("severity") or "").lower() in {"high", "critical"} for f in findings
        )
        is_safe_dev = (
            bool(meta.get("is_safe_dev"))
            or action in SAFE_DEV_ACTIONS
            or within_baseline
        ) and role_expected and not has_serious_finding
        if within_baseline and not has_serious_finding:
            event.setdefault("metadata", {})["baseline_match"] = True
        predicted_severity = self.trust.severity(findings, self.state.user_trust[user_id])
        if not manual_injection:
            duplicate = self._dedupe_hit(event, user_id, predicted_severity)
            if duplicate:
                return duplicate

        previous = self.state.user_trust[user_id]
        trust_score, trust_impact, findings = self.trust.next_trust(
            user_id,
            previous,
            findings,
            model_trust,
            is_locked=user_id in self.state.locked_users,
            is_safe_dev=False if manual_injection else is_safe_dev,
            enterprise_mode=enterprise_mode,
            realtime_mode=realtime_mode and not manual_injection,
            live_mode=realtime_mode,
            action_type=action,
        )
        self.state.user_trust[user_id] = trust_score
        # Mirror trust onto the endpoint registry so the SOC fleet view shows
        # the same number the analyst sees on the user card.
        if device_id:
            from backend.core.telemetry.endpoints import registry as _endpoint_registry
            _endpoint_registry.update_trust(device_id, trust_score)
        severity = self.trust.severity(findings, trust_score)
        # Centralized resolver — same logic powers UI badges + reports + assistant.
        resolution = resolve_status(trust_score, findings, has_critical_chain=False)
        status = resolution["status"]
        reasons = [f["why"] for f in findings]
        confidence = self._confidence(anomaly_score, findings)
        why_classification = (
            "critical: event can enable takeover, data loss, or network exposure"
            if status == "CRITICAL THREAT"
            else "suspicious: behavior differs from baseline and needs analyst review"
            if status == "Suspicious"
            else "normal: behavior matches learned baseline and no major rules fired"
        )

        result = {
            "event_id": event["event_id"],
            "user_id": user_id,
            "device_id": device_id,
            "hostname": hostname,
            "username": username,
            "event_type": event_type,
            "source": source,
            "system_mode": system_mode,
            "timestamp": event.get("timestamp"),
            "anomaly_score": anomaly_score,
            "model_trust": model_trust,
            "trust_score": trust_score,
            "trust_impact": trust_impact,
            "trust_delta": trust_impact,
            "previous_trust": previous,
            "status": status,
            "severity": severity,
            "trust_band": resolution["trust_band"],
            "status_label": resolution["label"],
            "status_color": resolution["color"],
            "tone": resolution["tone"],
            "rating": resolution["rating"],
            "confidence": confidence,
            "confidence_label": f"{confidence}% confidence this behavior is anomalous",
            "impacted_system_area": self._impacted_area(findings),
            "reasons": reasons,
            "rules": findings,
            "explanation": why_classification,
            "suggested_mitigation": findings[0]["mitigation"] if findings else "Continue monitoring.",
            "feature_vector": vector,
            "metadata": event.get("metadata", {}),
            "locked": user_id in self.state.locked_users,
        }
        self._remember_event(event, user_id, severity, result)

        self.state.push_history(user_id, {
            "event_id": event["event_id"],
            "timestamp": event.get("timestamp"),
            "trust_score": trust_score,
            "status": status,
            "severity": severity,
            "trust_impact": trust_impact,
        })
        self.state.record_activity(result)

        # Correlation pass
        chain = self.correlation.observe(result)
        if chain:
            result["attack_chain"] = chain
            self.state.attack_chains.appendleft(chain)
            if chain.get("severity") == "critical":
                chain_resolution = resolve_status(trust_score, findings, has_critical_chain=True)
                result.update({
                    "status": chain_resolution["status"],
                    "status_label": chain_resolution["label"],
                    "status_color": chain_resolution["color"],
                    "tone": chain_resolution["tone"],
                    "rating": chain_resolution["rating"],
                    "explanation": "critical: correlated attack chain confirmed",
                })
            if self.broadcaster:
                self.broadcaster.broadcast_threadsafe({
                    "type": "attack_chain",
                    "chain": chain,
                })

        # Phase 7 — group qualifying events into Incident objects so the
        # SOC sees narratives, not loose alerts. The registry is also
        # updated so endpoint cards show active_incidents counters.
        incident = incident_engine.observe(result)
        if incident is not None:
            from backend.core.telemetry.endpoints import registry as _ep_reg
            open_for_device = sum(
                1 for inc in incident_engine.open_incidents()
                if inc.affected_endpoint == result.get("hostname") or inc.hostname == result.get("hostname")
            )
            _ep_reg.set_active_incidents(result.get("device_id") or "_", open_for_device)
            if self.broadcaster:
                self.broadcaster.broadcast_threadsafe({
                    "type": "incident",
                    "incident": incident.to_dict(),
                })

        if self.broadcaster:
            # Phase 6 — aggregate duplicate non-critical events into per-bucket
            # cooldowns so the dashboard does not flood with identical rows.
            # Manual injection bypasses the cooldown: the analyst clicked it
            # deliberately and expects every injected event to surface now,
            # not be rolled into a bucket and delayed behind a cooldown.
            to_emit = result if manual_injection else suppression_engine.aggregate(result)
            if to_emit is not None:
                self.broadcaster.broadcast_threadsafe({
                    "type": "event",
                    "event": to_emit,
                })
        return result

    def analyze_batch(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [self.analyze_event(e) for e in events]

    # --- Read APIs ---
    def get_user_history(self, user_id: str) -> list[dict[str, Any]]:
        return list(self.state.user_history.get(user_id, []))

    def get_user_summary(self, user_id: str) -> dict[str, Any]:
        history = self.get_user_history(user_id)
        locked = user_id in self.state.locked_users
        if not history:
            current = self.state.user_trust.get(user_id, 100.0)
            res = resolve_status(current)
            return {
                "user_id": user_id,
                "events": 0,
                "current_trust": current,
                "avg_trust": None,
                "min_trust": None,
                "last_status": "Locked" if locked else res["status"],
                "trust_band": res["trust_band"],
                "tone": res["tone"],
                "color": res["color"],
                "locked": locked,
            }
        scores = [h["trust_score"] for h in history]
        current = history[-1]["trust_score"]
        res = resolve_status(current)
        return {
            "user_id": user_id,
            "events": len(history),
            "current_trust": current,
            "avg_trust": round(sum(scores) / len(scores), 2),
            "min_trust": min(scores),
            "last_status": history[-1]["status"],
            "trust_band": res["trust_band"],
            "tone": res["tone"],
            "color": res["color"],
            "locked": locked,
        }

    def get_alerts(self, limit: int = 20) -> list[dict[str, Any]]:
        return list(self.state.alerts)[:limit]

    def get_activity(self, limit: int = 30) -> list[dict[str, Any]]:
        return list(self.state.activity)[:limit]

    def get_file_history(self, limit: int = 50) -> list[dict[str, Any]]:
        return list(self.state.file_history)[:limit]

    def get_firewall_events(self, limit: int = 50) -> list[dict[str, Any]]:
        return list(self.state.firewall_events)[:limit]

    def get_attack_chains(self, limit: int = 12) -> list[dict[str, Any]]:
        return list(self.state.attack_chains)[:limit]

    def lock_user(self, user_id: str) -> dict[str, Any]:
        self.state.ensure_user(user_id)
        self.state.locked_users.add(user_id)
        self.state.user_trust[user_id] = min(self.state.user_trust[user_id], 25.0)
        return self.get_user_summary(user_id)

    def unlock_user(self, user_id: str) -> dict[str, Any]:
        self.state.ensure_user(user_id)
        self.state.locked_users.discard(user_id)
        # Lift just above the critical lockdown floor so auto-recovery can resume.
        self.state.user_trust[user_id] = max(self.state.user_trust[user_id], 65.0)
        return self.get_user_summary(user_id)

    def get_behavioral_metrics(self) -> dict[str, Any]:
        events = list(self.state.activity)
        n = len(events)
        if n == 0:
            return {
                "events": 0, "off_hours_pct": 0, "sensitive_access_pct": 0,
                "short_session_pct": 0, "avg_session_sec": 0, "external_ip_pct": 0,
                "anomaly_rate": 0, "login_time_deviation": 0, "action_frequency": 0,
                "session_irregularity": 0, "active_users": 0, "firewall_events": 0,
                "file_modifications": 0, "locked_users": len(self.state.locked_users),
            }
        off_hours = sum(1 for e in events if e["feature_vector"]["hour_of_day"] < WORK_HOUR_START or e["feature_vector"]["hour_of_day"] > WORK_HOUR_END)
        sensitive = sum(1 for e in events if e["feature_vector"]["resource_importance"] >= 8)
        short = sum(1 for e in events if e["feature_vector"]["session_duration_sec"] < 60)
        external = sum(1 for e in events if e["feature_vector"]["location_ip"] != NORMAL_IP)
        anomalies = sum(1 for e in events if e["status"] != "Normal")
        firewall = sum(1 for e in events if e["feature_vector"]["action_type"] in {"firewall_disable", "firewall_rule_change", "port_open"})
        file_mods = sum(1 for e in events if e["feature_vector"]["action_type"] in {"file_create", "file_modify", "file_delete", "file_download"})
        avg_sess = sum(e["feature_vector"]["session_duration_sec"] for e in events) / n
        avg_hour_delta = sum(abs(min(max(e["feature_vector"]["hour_of_day"], WORK_HOUR_START), WORK_HOUR_END) - e["feature_vector"]["hour_of_day"]) for e in events) / n
        per_user_counts = Counter(e["user_id"] for e in events if e.get("user_id"))
        session_irregularity = sum(1 for e in events if e["feature_vector"]["session_duration_sec"] < 60 or e["feature_vector"]["session_duration_sec"] > 2400)
        pct = lambda x: round(100 * x / n, 1)
        return {
            "events": n,
            "off_hours_pct": pct(off_hours),
            "sensitive_access_pct": pct(sensitive),
            "short_session_pct": pct(short),
            "avg_session_sec": round(avg_sess, 1),
            "external_ip_pct": pct(external),
            "anomaly_rate": pct(anomalies),
            "login_time_deviation": round(avg_hour_delta, 2),
            "action_frequency": round(n / max(1, len(per_user_counts)), 2),
            "session_irregularity": pct(session_irregularity),
            "active_users": len(per_user_counts),
            "firewall_events": firewall,
            "file_modifications": file_mods,
            "locked_users": len(self.state.locked_users),
        }

    def get_trust_overview(self, user_id: str | None = None) -> dict[str, Any]:
        focus_user = user_id
        if focus_user is None:
            ranked = [self.get_user_summary(u) for u in self.state.user_trust.keys()]
            if ranked:
                focus_user = min(ranked, key=lambda item: item["current_trust"] or 101)["user_id"]
        if focus_user:
            self.state.ensure_user(focus_user)
        history = self.get_user_history(focus_user) if focus_user else []
        latest = history[-1] if history else None
        trust_score = self.state.user_trust[focus_user] if focus_user else 100.0
        res = resolve_status(trust_score)
        if focus_user in self.state.locked_users:
            status = "Locked"
        elif latest:
            status = latest["status"]
        else:
            status = res["status"] if focus_user else "Awaiting activity"
        return {
            "focus_user": focus_user,
            "trust_score": trust_score,
            "status": status,
            "trust_band": res["trust_band"],
            "tone": res["tone"],
            "color": res["color"],
            "posture": res["posture"],
            "history": history,
            "avg_trust": round(sum(h["trust_score"] for h in history) / len(history), 2) if history else None,
            "min_trust": min((h["trust_score"] for h in history), default=None),
        }

    def dashboard_snapshot(
        self,
        risk_intel: Any,
        sim_status: dict[str, Any],
        focus_user: str | None = None,
        dataset: dict[str, Any] | None = None,
        mode: str = "Demo Mode",
        users: list[str] | None = None,
        session_summary: dict[str, Any] | None = None,
        telemetry_status: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if mode == "Live Monitoring Mode" and users:
            user_ids = users
        else:
            user_ids = users or sorted(self.state.user_trust.keys()) or ["ghost_01"]
        if focus_user not in user_ids:
            focus_user = user_ids[0] if user_ids else None
        trust = self.get_trust_overview(focus_user)
        users_summary = sorted(
            [self.get_user_summary(uid) for uid in user_ids],
            key=lambda item: ((item["current_trust"] is None), item["current_trust"] or 101),
        )
        chains = self.get_attack_chains()
        return {
            "trust": trust,
            "users": users_summary,
            "alerts": self.get_alerts(limit=14),
            "activity": self.get_activity(limit=40),
            "metrics": self.get_behavioral_metrics(),
            "breach_intelligence": risk_intel.snapshot(),
            "simulation": sim_status,
            "dataset": dataset,
            "system_mode": mode,
            "firewall_events": self.get_firewall_events(limit=20),
            "file_history": self.get_file_history(limit=20),
            "session_summary": session_summary or self.get_session_summary(),
            "attack_chains": chains,
            "telemetry": telemetry_status,
            "trust_bands": serialize_bands(),
        }

    def reset(self, keep_users: list[str] | None = None) -> None:
        self.state.reset(keep_users=keep_users)
        self.correlation.reset()
        self.trust.reset()
        self._event_dedup.clear()
        # Re-evaluating the same log MUST yield the same scores. These global
        # singletons accumulate cross-run state (learned baselines, suppression
        # buckets, grouped incidents, endpoint roll-ups). If they survive a
        # reset, a second evaluation of the same file diverges from the first.
        try:
            baseline_registry.reset()
            suppression_engine.reset()
            incident_engine.reset()
            from backend.core.telemetry.endpoints import registry as _endpoint_registry
            _endpoint_registry.reset()
        except Exception:
            pass

    def _dedupe_key(self, event: dict[str, Any], user_id: str) -> tuple[str, str, str]:
        # Severity intentionally not part of the key so the SAME process
        # spawning at low/medium severity collapses into one bucket. A new
        # high/critical hit short-circuits the dedup path entirely (see
        # _dedupe_hit) so genuine escalation still drops trust.
        vector = event.get("feature_vector") or {}
        meta = event.get("metadata") or {}
        action = str(vector.get("action_type") or event.get("event_type") or "")
        process = (
            meta.get("process_image")
            or meta.get("parent_name")
            or meta.get("cmdline")
            or meta.get("command")
            or action
        )
        process_text = str(process).lower()[:120]
        identity = str(meta.get("raw_process_username") or meta.get("process_username") or user_id)
        return (identity.lower(), action, process_text)

    def _dedupe_hit(self, event: dict[str, Any], user_id: str, severity: str) -> dict[str, Any] | None:
        # Always let critical/high through — they reflect real attacker behavior.
        if (severity or "").lower() in {"critical", "high"}:
            return None
        key = self._dedupe_key(event, user_id)
        now = time.time()
        last = self._event_dedup.get(key)
        if not last:
            return None
        last_ts, prior = last
        if now - last_ts > self._dedup_window_sec:
            return None
        prior["duplicate_count"] = int(prior.get("duplicate_count") or 1) + 1
        prior["repeat_label"] = f"Repeated {prior['duplicate_count']}x"
        meta = prior.setdefault("metadata", {})
        meta["duplicate_count"] = prior["duplicate_count"]
        meta["repeat_label"] = prior["repeat_label"]
        # Refresh the timer so a slow drip still collapses.
        self._event_dedup[key] = (now, prior)
        return {
            "event_id": event.get("event_id"),
            "suppressed": True,
            "suppressed_reason": "duplicate_event_family",
            "duplicate_of": prior.get("event_id"),
            "duplicate_count": prior["duplicate_count"],
            "user_id": user_id,
        }

    def _remember_event(self, event: dict[str, Any], user_id: str, severity: str, result: dict[str, Any]) -> None:
        self._event_dedup[self._dedupe_key(event, user_id)] = (time.time(), result)

    # Matches `net user <name> [password] /add` and `net1.exe user <name> /add`.
    # Password token is optional so the synthetic local-user-scan events from
    # telemetry_engine (which only know the new account name) also register.
    # Tolerates: full path (C:\Windows\System32\net.exe ...), net1.exe dispatcher,
    # missing password (/add with no pw), quoted passwords, /add or /delete.
    _NET_USER_RE = re.compile(
        r"net1?(?:\.exe)?\s+user\s+([A-Za-z0-9._\-$]{1,32})\b[^\r\n]*?/(add|delete)",
        re.IGNORECASE,
    )

    def _register_added_users(self, event: dict[str, Any], hostname: str | None) -> None:
        """If event carries `net user X /add` or `/delete`, surface the target
        account in the SOC fleet view + stamp the event with `target_user` so
        the UI alert highlights the new principal (not just the actor).
        """
        meta = event.setdefault("metadata", {})
        cmd = (
            meta.get("cmdline")
            or meta.get("command")
            or event.get("command")
            or ""
        )
        if not cmd:
            return
        match = self._NET_USER_RE.search(str(cmd))
        if not match:
            return
        target_user = match.group(1).lstrip("\\").lstrip("/")
        op = match.group(2).lower()
        if not target_user:
            return
        # Stamp event so UI can render the target alongside the actor.
        meta["target_user"] = target_user
        meta["target_user_op"] = op
        # If the actor is the SOC operator (logged-in console user), treat
        # this as analyst-routine — don't bleed trust off them just for
        # provisioning a demo account. Threat detection still applies to
        # net user commands run by anyone else.
        actor = str(event.get("user_id") or event.get("username") or "").lower()
        if actor and self._local_operator and actor == self._local_operator:
            meta["analyst_initiated"] = True
            meta["is_dangerous"] = False
            meta["is_safe_dev"] = True
            meta["classifier_tag"] = "analyst_admin_routine"
            vec = event.get("feature_vector") or {}
            vec["action_type"] = "soc_admin_action"
            vec["resource_importance"] = min(int(vec.get("resource_importance", 2)), 3)
        try:
            from backend.core.telemetry.endpoints import registry as _endpoint_registry
            host = hostname or event.get("hostname") or "endpoint"
            digest = hashlib.sha1(f"{host}:{target_user}".encode("utf-8")).hexdigest()[:10]
            device_id = f"endpoint-{digest}"
            if op == "add":
                self.state.ensure_user(target_user)
                _endpoint_registry.register(
                    device_id=device_id,
                    hostname=host,
                    username=target_user,
                    ip_address=(event.get("metadata") or {}).get("local_ip", "127.0.0.1"),
                    os=(event.get("metadata") or {}).get("os") or "Windows",
                    persona="user",
                    tags=["net-user-add"],
                )
            elif op == "delete":
                ep = _endpoint_registry.get(device_id)
                if ep is not None and "deleted" not in ep.tags:
                    ep.tags.append("deleted")
        except Exception:
            pass

    @staticmethod
    def _confidence(anomaly_score: float, findings: list[dict[str, Any]]) -> int:
        severity_bonus = {"critical": 34, "high": 24, "medium": 12, "low": 0}
        rule_bonus = sum(severity_bonus.get(f["severity"], 0) for f in findings)
        raw = anomaly_score * 100 + min(45, rule_bonus)
        if not findings:
            raw = min(raw, 18)
        return int(max(1, min(99, round(raw))))

    @staticmethod
    def _impacted_area(findings: list[dict[str, Any]]) -> str:
        areas = [f.get("system_area") for f in findings if f.get("system_area")]
        return areas[0] if areas else "Behavior Analytics"

    def get_session_summary(self) -> dict[str, Any]:
        events = list(self.state.activity)
        alerts = list(self.state.alerts)
        users = sorted({e["user_id"] for e in events if e.get("user_id")})
        critical = [e for e in events if e.get("status") == "CRITICAL THREAT"]
        actions = Counter(e["feature_vector"]["action_type"] for e in events if e.get("feature_vector"))
        trust_changes = {}
        for user_id in users:
            start = self.state.user_start_trust.get(user_id, 100.0)
            current = self.state.user_trust.get(user_id, 100.0)
            trust_changes[user_id] = {"start": start, "current": current, "delta": round(current - start, 2)}
        progression = [
            {
                "timestamp": e.get("timestamp"),
                "user_id": e.get("user_id"),
                "status": e.get("status"),
                "action": e.get("feature_vector", {}).get("action_type"),
                "trust_score": e.get("trust_score"),
                "reason": (e.get("reasons") or ["Normal activity"])[0],
            }
            for e in reversed(events[-20:])
        ]
        chains = self.get_attack_chains()
        chain_names = sorted({c["name"] for c in chains})
        narrative = self._build_narrative(users, critical, actions, alerts, chain_names)
        rating = overall_session_rating(
            trust_scores=[self.state.user_trust.get(u, 100.0) for u in users] or [100.0],
            critical_events=len(critical),
            chains=chains,
        )
        # Recommended actions — deduped, executive-friendly verbs.
        mitigations = sorted({e.get("suggested_mitigation") for e in alerts if e.get("suggested_mitigation")})[:6]
        recommended_actions = self._executive_actions(rating, chain_names, len(critical))
        return {
            "started_at": self.state.session_started_at,
            "generated_at": datetime.now().isoformat(),
            "total_events": len(events),
            "users_impacted": users,
            "suspicious_actions": actions.most_common(8),
            "critical_events": len(critical),
            "alert_count": len(alerts),
            "trust_changes": trust_changes,
            "attack_progression": progression,
            "attack_chains": chains,
            "recommended_mitigations": mitigations,
            "recommended_actions": recommended_actions,
            "narrative": narrative,
            "rating": rating,
            "key_findings": self._key_findings(alerts, chains, len(critical)),
        }

    @staticmethod
    def _executive_actions(rating: str, chain_names: list[str], critical_events: int) -> list[str]:
        actions: list[str] = []
        if rating in ("HIGH", "CRITICAL"):
            actions.extend([
                "Isolate affected endpoint(s) from production network.",
                "Rotate credentials for impacted user accounts.",
                "Review firewall policies and restore baseline if modified.",
            ])
        if "Privilege Takeover Chain" in chain_names:
            actions.append("Audit privileged-role assignments; revoke unexpected elevations.")
        if "Insider Exfiltration Chain" in chain_names:
            actions.append("Lock down sensitive shares; correlate with DLP logs.")
        if rating == "MEDIUM":
            actions.append("Open analyst ticket for behavior review; continue monitoring.")
        if rating == "LOW" and critical_events == 0:
            actions.append("No active containment required. Maintain baseline monitoring.")
        return actions

    @staticmethod
    def _key_findings(alerts: list[dict[str, Any]], chains: list[dict[str, Any]], critical_count: int) -> list[str]:
        findings: list[str] = []
        if critical_count:
            findings.append(f"{critical_count} critical-severity event(s) observed.")
        if chains:
            findings.append(f"{len(chains)} correlated attack chain(s) detected: {', '.join(sorted({c['name'] for c in chains}))}.")
        unique_users = sorted({a.get("user_id") for a in alerts if a.get("user_id")})
        if unique_users:
            findings.append(f"Affected users: {', '.join(unique_users[:6])}.")
        if not findings:
            findings.append("No notable findings — behavior aligned with baseline.")
        return findings

    @staticmethod
    def _build_narrative(
        users: list[str],
        critical_events: list[dict[str, Any]],
        actions: Counter,
        alerts: list[dict[str, Any]],
        chain_names: list[str],
    ) -> str:
        if not users:
            return "No activity has been observed yet. Start the simulation or live monitoring to populate the timeline."
        worst_user = None
        if alerts:
            worst_user = alerts[0].get("user_id")
        story = (
            f"During this session, {len(users)} user(s) were observed. "
        )
        if worst_user:
            story += f"The system focused on {worst_user} after early signs of behavior drift. "
        if critical_events:
            top_actions = ", ".join(a for a, _ in actions.most_common(3))
            story += (
                f"As the session evolved, {len(critical_events)} critical event(s) appeared, including {top_actions}. "
                "These actions changed network exposure, touched sensitive files, or attempted privilege elevation. "
            )
        if chain_names:
            story += f"Correlated attack patterns detected: {', '.join(chain_names)}. "
        if alerts:
            story += "The platform classified the sequence as a high-risk insider-style threat and recommends immediate analyst review."
        else:
            story += "No alerts triggered during this session — behavior remained aligned with baseline."
        return story


__all__ = ["ThreatDetector", "MITIGATIONS", "SYSTEM_AREAS"]


def meta_hostname(event: dict[str, Any]) -> str:
    meta = event.get("metadata") or {}
    return meta.get("hostname") or socket.gethostname() or "local-endpoint"


def meta_username(event: dict[str, Any]) -> str:
    meta = event.get("metadata") or {}
    return meta.get("username") or getpass.getuser()


def meta_device_id(event: dict[str, Any], hostname: str, username: str) -> str:
    meta = event.get("metadata") or {}
    if meta.get("device_id"):
        return str(meta["device_id"])
    digest = hashlib.sha1(f"{hostname}:{username}".encode("utf-8")).hexdigest()[:10]
    return f"endpoint-{digest}"
