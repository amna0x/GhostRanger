"""Executive-friendly SOC report generator.

Reports stay grounded in detector state: no invented incidents, no compromise
claims unless critical events or correlated chains exist.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from backend.core.severity import band_for, overall_session_rating


def build_report(summary: dict[str, Any], detector_state: dict[str, Any]) -> dict[str, Any]:
    trust_values = [v for v in detector_state.get("user_trust", {}).values()] or [100.0]
    rating = summary.get("rating") or overall_session_rating(
        trust_scores=trust_values,
        critical_events=summary.get("critical_events", 0),
        chains=summary.get("attack_chains") or [],
    )
    current_trust = round(min(trust_values), 2) if trust_values else 100.0
    band = band_for(current_trust)
    chains = summary.get("attack_chains") or []
    critical_events = int(summary.get("critical_events", 0) or 0)

    # Phase 8 — pull live incident snapshot + endpoint fleet for the
    # narrative sections. Imports are local so report_generator stays
    # importable from train scripts that don't boot the FastAPI app.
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

    affected_endpoints = _affected_endpoints(incidents, endpoints, summary)

    structured = {
        "generated_at": datetime.now().isoformat(),
        "executive_summary": _executive_summary(summary, rating, band, chains, critical_events, incidents),
        "behavioral_analysis_summary": _plain_english(summary, rating, chains, critical_events),
        # Legacy alias kept so older clients that still read "plain_english"
        # don't break before the next release. Both keys carry the same text.
        "plain_english": _plain_english(summary, rating, chains, critical_events),
        "affected_systems": affected_endpoints,
        "suspicious_behaviors": _suspicious_behaviors_narrative(summary, incidents),
        "trust_trend_explanation": _trust_trend_narrative(summary, current_trust, band),
        "attack_chain_narrative": _attack_chain_narrative(chains, incidents),
        "risk_assessment": {
            "current_trust_score": current_trust,
            "overall_system_state": band.label,
            "severity_level": rating,
            "attack_chain_presence": bool(chains) or any(i.get("severity") in {"critical", "high"} for i in incidents),
            "confidence_level": _confidence(summary, chains, critical_events),
        },
        "recommended_actions": _actions(summary, rating, chains, critical_events, incidents),
        "incident_summary": _incident_summary(summary, incidents),
        "incidents": incidents,
        "technical_findings": _technical_findings(summary),
        "trust_progression": _trust_progression(summary),
    }
    return {
        "markdown": _render_markdown(structured),
        "structured": structured,
        "raw_appendix": summary.get("attack_progression", []),
    }


def _affected_endpoints(incidents: list, endpoints: list, summary: dict) -> list[dict[str, Any]]:
    affected_hosts = {i.get("affected_endpoint") for i in incidents if i.get("affected_endpoint")}
    out = []
    for ep in endpoints:
        if ep.get("hostname") in affected_hosts or ep.get("active_alerts", 0) > 0:
            out.append({
                "hostname": ep.get("hostname"),
                "username": ep.get("username"),
                "trust_score": ep.get("trust_score"),
                "active_alerts": ep.get("active_alerts", 0),
                "active_incidents": ep.get("active_incidents", 0),
                "health": ep.get("health"),
            })
    if not out and summary.get("users_impacted"):
        out.append({"hostname": "—", "username": ", ".join(summary["users_impacted"][:5])})
    return out


def _suspicious_behaviors_narrative(summary: dict, incidents: list) -> str:
    if not incidents and not summary.get("alert_count"):
        return "No suspicious behaviors were observed during the session."
    bullets = []
    for inc in incidents[:5]:
        bullets.append(
            f"{inc.get('title')} on {inc.get('affected_endpoint')} ({inc.get('event_count', 0)} events, severity {inc.get('severity')})."
        )
    if not bullets:
        bullets.append(f"{summary.get('alert_count', 0)} ungrouped alerts pending analyst review.")
    return " ".join(bullets)


def _trust_trend_narrative(summary: dict, current_trust: float, band) -> str:
    changes = summary.get("trust_changes") or {}
    if not changes:
        return f"Trust held at {current_trust:.0f}/100 ({band.label})."
    deltas = [(u, c.get("delta", 0)) for u, c in changes.items()]
    deltas.sort(key=lambda x: x[1])
    biggest_drop = deltas[0]
    biggest_gain = deltas[-1]
    if biggest_drop[1] >= 0:
        return f"All users gained or held trust this session. Lowest current: {current_trust:.0f}/100."
    parts = [f"{biggest_drop[0]} lost {abs(biggest_drop[1]):.0f} trust points and is currently in the {band.label.lower()} band."]
    if biggest_gain[1] > 0:
        parts.append(f"{biggest_gain[0]} recovered {biggest_gain[1]:.0f} points after returning to baseline behavior.")
    return " ".join(parts)


def _attack_chain_narrative(chains: list, incidents: list) -> str:
    if not chains and not any(i.get("severity") in {"critical", "high"} for i in incidents):
        return "No correlated attack chain was detected."
    parts = []
    for c in chains[:3]:
        parts.append(f"{c.get('name')}: {c.get('explanation') or 'multi-step suspicious activity confirmed'}.")
    for inc in incidents[:3]:
        if inc.get("severity") in {"critical", "high"}:
            parts.append(f"{inc.get('title')} ({', '.join(inc.get('mitre_tags', []))}) on {inc.get('affected_endpoint')}.")
    return " ".join(parts) or "Multiple high-severity events grouped into incident timeline — review the incident view for the full sequence."


def _executive_summary(summary: dict[str, Any], rating: str, band, chains: list[dict[str, Any]], critical_events: int, incidents: list[dict[str, Any]] | None = None) -> str:
    total = summary.get("total_events", 0)
    users = summary.get("users_impacted", [])
    alerts = summary.get("alert_count", 0)
    if rating in ("LOW", "MEDIUM") and critical_events == 0 and not chains:
        return (
            f"The monitoring system analyzed {total} event(s) across {len(users)} user(s). "
            f"{alerts} event(s) required review. Current state is {band.label.lower()}, with no confirmed attack chain."
        )
    if critical_events or chains:
        return (
            f"The monitoring system analyzed {total} event(s) across {len(users)} user(s). "
            f"{critical_events} critical event(s) and {len(chains)} correlated chain(s) were observed. "
            "Immediate analyst review is recommended for the affected identity or endpoint."
        )
    return (
        f"The monitoring system analyzed {total} event(s). Behavior drift was observed, "
        "but available evidence does not confirm compromise."
    )


def _plain_english(summary: dict[str, Any], rating: str, chains: list[dict[str, Any]], critical_events: int) -> str:
    if not summary.get("total_events"):
        return "No activity has been recorded yet."
    if rating == "LOW":
        return "Activity looked normal overall. The system did not find evidence of a serious security incident."
    if rating == "MEDIUM":
        return (
            "The system saw behavior outside the normal pattern. That does not prove an attack, "
            "but it should be reviewed by an analyst."
        )
    if critical_events or chains:
        return (
            "The system saw actions that can weaken protection, change access, or create persistence. "
            "These events should be checked quickly because they can support a real intrusion."
        )
    return "Risk is elevated. Review the unusual actions before treating the endpoint as fully clear."


def _confidence(summary: dict[str, Any], chains: list[dict[str, Any]], critical_events: int) -> str:
    if chains or critical_events >= 2:
        return "high"
    if critical_events == 1 or summary.get("alert_count", 0) >= 3:
        return "medium"
    return "low"


def _actions(summary: dict[str, Any], rating: str, chains: list[dict[str, Any]], critical_events: int, incidents: list[dict[str, Any]] | None = None) -> list[str]:
    incidents = incidents or []
    if rating == "LOW" and critical_events == 0 and not chains and not incidents:
        return ["No containment required. Continue baseline monitoring."]
    actions = ["Review latest alert evidence and confirm whether the activity was authorized."]
    if critical_events or chains:
        actions.extend([
            "Isolate the affected endpoint if firewall, antivirus, privilege, or persistence changes are confirmed.",
            "Rotate credentials for impacted accounts.",
            "Restore firewall and endpoint-protection settings to the approved baseline.",
        ])
    if any(c.get("name") == "Privilege Takeover Chain" for c in chains):
        actions.append("Audit privileged groups and revoke unexpected role changes.")
    if any(c.get("name") == "Insider Exfiltration Chain" for c in chains):
        actions.append("Review sensitive file access and compare with DLP or file-share logs.")
    # Per-incident recommended-actions roll up.
    seen = set()
    for inc in incidents:
        for rec in inc.get("recommended_actions", [])[:2]:
            if rec not in seen:
                actions.append(rec)
                seen.add(rec)
    return actions


def _incident_summary(summary: dict[str, Any], incidents: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    incidents = incidents or []
    return {
        "started_at": summary.get("started_at"),
        "generated_at": summary.get("generated_at"),
        "total_events": summary.get("total_events", 0),
        "users_impacted": summary.get("users_impacted", []),
        "alert_count": summary.get("alert_count", 0),
        "critical_events": summary.get("critical_events", 0),
        "attack_chains": [c.get("name") for c in summary.get("attack_chains", [])],
        "incidents_open": sum(1 for i in incidents if not i.get("closed")),
        "incidents_total": len(incidents),
    }


def _technical_findings(summary: dict[str, Any]) -> list[dict[str, Any]]:
    findings = []
    for step in summary.get("attack_progression", [])[-20:]:
        findings.append({
            "timestamp": step.get("timestamp"),
            "user_id": step.get("user_id"),
            "action": step.get("action"),
            "status": step.get("status"),
            "trust_score": step.get("trust_score"),
            "reason": step.get("reason"),
        })
    return findings


def _trust_progression(summary: dict[str, Any]) -> list[dict[str, Any]]:
    rows = []
    for user, change in (summary.get("trust_changes") or {}).items():
        current = change.get("current", 100)
        band = band_for(current)
        rows.append({
            "user": user,
            "start": change.get("start", 100),
            "current": current,
            "delta": change.get("delta", 0),
            "state": band.label,
        })
    return rows


def _render_markdown(s: dict[str, Any]) -> str:
    lines: list[str] = []
    lines.append("# GhostRanger SOC Investigation Report")
    lines.append("")
    lines.append(f"Generated: {s['generated_at']}")
    lines.append("")
    lines.append("## Executive Summary")
    lines.append("")
    lines.append(s["executive_summary"])
    lines.append("")
    lines.append("## Explanation")
    lines.append("")
    lines.append(s.get("behavioral_analysis_summary") or s.get("plain_english", ""))
    lines.append("")
    lines.append("## Affected Systems")
    lines.append("")
    if not s.get("affected_systems"):
        lines.append("- No endpoints have active alerts or incidents.")
    else:
        for sys_row in s["affected_systems"]:
            lines.append(
                f"- {sys_row.get('hostname')} ({sys_row.get('username') or '—'}): "
                f"trust {sys_row.get('trust_score', '—')}, "
                f"{sys_row.get('active_alerts', 0)} alerts, "
                f"{sys_row.get('active_incidents', 0)} incidents, "
                f"health {sys_row.get('health', '—')}."
            )
    lines.append("")
    lines.append("## Suspicious Behaviors")
    lines.append("")
    lines.append(s.get("suspicious_behaviors", "—"))
    lines.append("")
    lines.append("## Trust Trend")
    lines.append("")
    lines.append(s.get("trust_trend_explanation", "—"))
    lines.append("")
    lines.append("## Attack Chain Narrative")
    lines.append("")
    lines.append(s.get("attack_chain_narrative", "—"))
    lines.append("")
    lines.append("## Risk Assessment")
    lines.append("")
    risk = s["risk_assessment"]
    lines.append(f"- Current trust score: {risk['current_trust_score']}")
    lines.append(f"- Overall system state: {risk['overall_system_state']}")
    lines.append(f"- Severity level: {risk['severity_level']}")
    lines.append(f"- Attack chain present: {risk['attack_chain_presence']}")
    lines.append(f"- Confidence level: {risk['confidence_level']}")
    lines.append("")
    lines.append("## Recommended Actions")
    lines.append("")
    for action in s["recommended_actions"]:
        lines.append(f"- {action}")
    lines.append("")
    lines.append("## Incident Summary")
    lines.append("")
    incident = s["incident_summary"]
    lines.append(f"- Total events: {incident['total_events']}")
    lines.append(f"- Alerts: {incident['alert_count']}")
    lines.append(f"- Critical events: {incident['critical_events']}")
    lines.append(f"- Users impacted: {', '.join(incident['users_impacted']) or 'none'}")
    lines.append(f"- Attack chains: {', '.join(incident['attack_chains']) or 'none'}")
    lines.append("")
    lines.append("## Technical Findings")
    lines.append("")
    if not s["technical_findings"]:
        lines.append("- No technical findings recorded.")
    else:
        for finding in s["technical_findings"]:
            lines.append(
                f"- {finding.get('timestamp')}: {finding.get('user_id')} "
                f"{finding.get('action')} -> {finding.get('status')} "
                f"(trust {finding.get('trust_score')}). {finding.get('reason')}"
            )
    return "\n".join(lines)
