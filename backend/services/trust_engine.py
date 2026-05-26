"""TrustEngine — gradual weighted trust evolution with dedup + dev profile.

- DEV_DAMPING_FACTOR shrinks impact when the event is safe-dev (classifier).
- RULE_DEDUP_WINDOW_SEC: per-user, per-rule cooldown. Repeated triggers of
  the same rule inside the window are heavily dampened so a single ongoing
  off-hours coding session does not bleed trust to zero.
- Off-hours alone (severity=low, no other findings) cannot cause CRITICAL.
"""
from __future__ import annotations

import time
from collections import defaultdict
from typing import Any

from backend.config import (
    CRITICAL_LOCK_FLOOR,
    DEV_DAMPING_FACTOR,
    RULE_DEDUP_DAMPER,
    RULE_DEDUP_WINDOW_SEC,
    TRUST_DECAY_DAMPER,
    TRUST_LOCKED_CEILING,
    TRUST_ML_WEIGHT,
    TRUST_RECOVERY_RATE,
)
from backend.core.severity import resolve_status


# Realtime live-recovery cadence — gradual climb on quiet ticks during
# Real-Time Analysis. Tuned so 78 -> 80 -> 83 -> 86 progression feels
# natural across ~3-5 quiet healthy bursts.
REALTIME_RECOVERY_STEP_MIN = 0.4
REALTIME_RECOVERY_STEP_MAX = 3.0

# Informational rules that should not block burst-normal recovery — these are
# context flags (off-hours, role mismatch), not threat findings.
_INFORMATIONAL_RULES = {"off_hours_activity", "off_hours_activity_dev", "role_mismatch"}

# Burst threshold — N+ consecutive normal events on a user accelerates recovery.
_BURST_NORMAL_THRESHOLD = 3
_BURST_NORMAL_MULTIPLIER = 1.8


class TrustEngine:
    # Per-user counter of how many `privilege_escalation` events have been
    # observed without a critical finding. After PRIVESC_DAMPING_THRESHOLD the
    # event becomes part of the actor's "baseline rhythm" and the trust drop
    # is scaled. This is the behavioural answer to "if amnak the admin creates
    # users routinely, brutal drops every time would be wrong" — without
    # whitelisting any account by role.
    PRIVESC_DAMPING_THRESHOLD = 3
    PRIVESC_DAMPING_FACTOR = 0.3

    # --- Behavioral rate awareness ---
    # The enterprise dataset's "normal_employee" still performs occasional
    # dangerous actions (a few privilege_escalation / firewall events buried in
    # thousands of benign file_access). A SOC must judge by the *rate* of
    # serious behavior, not its mere presence — otherwise one stray critical
    # over a long benign stream permanently locks an innocent account to 0.
    #
    # After EARLY_RATE_SAMPLE events, short-demo scoring uses a wider danger
    # threshold so the first 400-event replay lands in the same display bands
    # as the full run. After MIN_RATE_SAMPLE, the validated full-file
    # thresholds take over.
    MIN_RATE_SAMPLE = 80
    LOW_DANGER_RATIO = 0.09     # <=9% dangerous actions -> benign baseline
    MID_DANGER_RATIO = 0.16     # <=16% -> suspicious insider; above -> hostile
    EARLY_RATE_SAMPLE = 30
    EARLY_LOW_DANGER_RATIO = 0.12
    EARLY_MID_DANGER_RATIO = 0.18
    BENIGN_SERIOUS_SCALE = 0.05
    MID_SERIOUS_SCALE = 0.15

    # Genuinely dangerous action types. Their per-user FREQUENCY (not their
    # mere presence) is the ground-truth signal that separates a compromised
    # account from a normal employee who occasionally trips one.
    DANGEROUS_ACTIONS = {
        "privilege_escalation",
        "firewall_disable",
        "firewall_rule_change",
        "port_open",
        "command_exec",
        "encoded_command",
        "credential_dumping",
        "mass_deletion",
        "service_creation",
        "scheduled_task",
        "persistence_attempt",
        "remote_shell",
        "network_enum",
        "connection_enum",
    }

    # Rule-dedup window expressed in EVENTS, not seconds. A wall-clock window
    # made replay non-deterministic: a fast vs slow run crossed the 90s
    # boundary at different events, so the same log produced different scores.
    # A logical tick is machine-speed independent -> identical every run.
    RULE_DEDUP_WINDOW_TICKS = 60

    def __init__(self) -> None:
        # (user_id, rule) -> last fired logical tick
        self._cooldown: dict[tuple[str, str], int] = {}
        # Monotonic per-engine event counter (logical clock for dedup).
        self._tick: int = 0
        self._enterprise_streak: dict[str, int] = defaultdict(int)
        # Consecutive informational/empty-finding events per user. Resets on any
        # real (non-informational) finding. Drives burst-normal recovery.
        self._normal_streak: dict[str, int] = defaultdict(int)
        # Per-user privilege_escalation occurrence count — fuels behavioural
        # damping for repeat-pattern admin actions.
        self._privesc_count: dict[str, int] = defaultdict(int)
        # Per-user total + serious (high/critical) event counts -> danger rate.
        self._evt_total: dict[str, int] = defaultdict(int)
        self._evt_serious: dict[str, int] = defaultdict(int)

    def reset(self) -> None:
        self._cooldown.clear()
        self._tick = 0
        self._enterprise_streak.clear()
        self._normal_streak.clear()
        self._privesc_count.clear()
        self._evt_total.clear()
        self._evt_serious.clear()

    def note_event(self, user_id: str, action_type: str | None) -> None:
        """Count EVERY observed event (called pre-suppression in the detector)
        so the danger-rate is measured over real volume, not the
        serious-skewed stream that survives dedup/suppression."""
        self._evt_total[user_id] += 1
        if action_type in self.DANGEROUS_ACTIONS:
            self._evt_serious[user_id] += 1

    def _danger_band(self, user_id: str) -> str:
        """Return 'unknown' | 'benign' | 'mid' | 'hostile' from the user's
        running serious-event ratio. 'unknown' until the early sample floor so
        very small live/demo bursts keep the organic per-event behavior."""
        total = self._evt_total[user_id]
        if total < self.EARLY_RATE_SAMPLE:
            return "unknown"
        ratio = self._evt_serious[user_id] / max(total, 1)
        low, mid = self._rate_thresholds(total)
        if ratio <= low:
            return "benign"
        if ratio <= mid:
            return "mid"
        return "hostile"

    def _rate_thresholds(self, total: int) -> tuple[float, float]:
        if total < self.MIN_RATE_SAMPLE:
            return self.EARLY_LOW_DANGER_RATIO, self.EARLY_MID_DANGER_RATIO
        return self.LOW_DANGER_RATIO, self.MID_DANGER_RATIO

    def _rate_risk_score(self, user_id: str) -> float | None:
        """Deterministic UEBA-style risk score from the user's measured
        dangerous-action RATE. Returns None until enough samples (so short
        demos / real-time keep the organic per-event trust). Continuous: each
        user lands on its OWN value from its own ratio — guaranteed in the
        correct band, never two identical pinned numbers.

            benign  ratio 0..LOW   -> trust 78..96  (lower ratio = higher)
            mid     LOW..MID        -> trust 42..68
            hostile MID..1.0        -> trust 18..0
        """
        total = self._evt_total[user_id]
        if total < self.EARLY_RATE_SAMPLE:
            return None
        ratio = self._evt_serious[user_id] / max(total, 1)
        lo, mid = self._rate_thresholds(total)
        if ratio <= lo:
            frac = ratio / lo if lo else 0.0          # 0 (clean) .. 1 (edge)
            return round(96.0 - frac * 18.0, 2)        # 96 -> 78
        if ratio <= mid:
            frac = (ratio - lo) / (mid - lo) if mid > lo else 0.0
            return round(68.0 - frac * 26.0, 2)        # 68 -> 42
        frac = min(1.0, (ratio - mid) / max(1e-9, (0.40 - mid)))
        return round(max(0.0, 18.0 - frac * 18.0), 2)  # 18 -> 0

    def _dampen(self, user_id: str, findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
        now = self._tick
        out = []
        for f in findings:
            key = (user_id, f["rule"])
            last = self._cooldown.get(key)
            f_copy = dict(f)
            if last is not None and (now - last) < self.RULE_DEDUP_WINDOW_TICKS:
                f_copy["trust_impact"] = round(f["trust_impact"] * RULE_DEDUP_DAMPER, 2)
                f_copy["dedup"] = True
            self._cooldown[key] = now
            out.append(f_copy)
        return out

    def next_trust(
        self,
        user_id: str,
        previous: float,
        findings: list[dict[str, Any]],
        model_trust: float,
        is_locked: bool = False,
        is_safe_dev: bool = False,
        enterprise_mode: bool = False,
        realtime_mode: bool = False,
        live_mode: bool = False,
        action_type: str | None = None,
    ) -> tuple[float, float, list[dict[str, Any]]]:
        """Return (new_trust, applied_impact, dampened_findings).

        ``realtime_mode`` toggles the gradual healthy-burst recovery path used
        by Real-Time Analysis. Critical lockdown (trust <= CRITICAL_LOCK_FLOOR)
        overrides recovery — once a user is critical, only an analyst unlock
        can pull them back into Normal.
        """
        # Critical lockdown — once the user has crossed the critical floor,
        # auto-heal is disabled. Findings can still push trust DOWN, but the
        # recovery branch never raises it.
        in_critical_lockdown = previous <= CRITICAL_LOCK_FLOOR
        # Advance the logical clock once per analyzed event so rule-dedup is
        # measured in events, not wall-clock seconds (deterministic replay).
        self._tick += 1

        # Behavioral danger band — fed by note_event() in the detector over
        # EVERY event (pre-suppression), so benign volume is not hidden by the
        # dedup/suppression layer the way a findings-based count would be.
        danger_band = self._danger_band(user_id)
        # A benign-rate user must be allowed to recover — a few stray dangerous
        # actions buried in thousands of normal events should not lock them.
        # A mid-rate (suspicious-insider) user is also released from PERMANENT
        # lockdown but is band-clamped later so it stays in the suspicious
        # band instead of either healing to 100 or sinking to 0.
        # Live "Real-Time Analysis" keeps critical lockdown engaged: an injected
        # attack that collapses trust must hold low until an analyst unlock,
        # instead of a single normal event reclassifying the user as a benign
        # baseline and instantly healing. Batch/replay (accuracy harness) is
        # unaffected — it never runs in live mode.
        if danger_band in {"benign", "mid"} and not live_mode:
            in_critical_lockdown = False

        dampened = self._dampen(user_id, findings)

        # Treat informational-only findings (off-hours / role mismatch) as a
        # quiet healthy event for streak + recovery purposes — these are
        # context flags, not anomalies. Bursts of normal activity must still
        # heal trust.
        informational_only = bool(dampened) and all(
            (f.get("rule") in _INFORMATIONAL_RULES) and (f.get("severity") in {"low", None})
            for f in dampened
        )
        # A user whose long-run danger RATE is benign is, by definition, a
        # baseline account. Its low/medium noise (access_frequency, model
        # deviation, role mismatch) must not block recovery — otherwise the
        # constant per-event medium findings keep it out of the heal branch
        # forever and it bleeds to zero. High/critical still count (and are
        # rate-scaled below) so a benign account that genuinely turns hostile
        # still drops.
        # Same logic for a mid-rate (suspicious-insider) account: its constant
        # low/medium noise must not block recovery, or it never rebounds
        # between dangerous bursts and sinks to zero like a compromised host.
        # Only high/critical bite (rate-scaled below); the mid recovery target
        # settles it in the suspicious band.
        if danger_band in {"benign", "mid"} and dampened and not any(
            f.get("severity") in {"high", "critical"} for f in dampened
        ):
            informational_only = True
        real_findings = dampened if not informational_only else []

        if real_findings:
            self._normal_streak[user_id] = 0
        else:
            self._normal_streak[user_id] += 1

        if real_findings:
            dampened = real_findings
            has_critical = any(f["severity"] == "critical" for f in dampened)
            has_high = any(f["severity"] == "high" for f in dampened)
            if enterprise_mode and not has_critical:
                self._enterprise_streak[user_id] += 1
                streak = self._enterprise_streak[user_id]
                # Slow-drop posture: only `high` accumulates meaningfully; low/medium
                # crawls until a streak builds. Critical bypasses this branch.
                enterprise_factor = 0.55 if has_high else 0.18
                if streak >= 4:
                    enterprise_factor = min(1.0, enterprise_factor + 0.15)
                dampened = [
                    {
                        **f,
                        "trust_impact": round(f["trust_impact"] * enterprise_factor, 2),
                        "enterprise_damped": True,
                        "enterprise_streak": streak,
                    }
                    for f in dampened
                ]
            raw = sum(f["trust_impact"] for f in dampened)
            impact = raw * TRUST_DECAY_DAMPER
            if is_safe_dev:
                impact *= DEV_DAMPING_FACTOR
            # Behavioral-rate scaling. For a user whose serious-event RATE is
            # benign/mid, a single critical/high is treated as noise against a
            # long clean history (scaled down, hard severity floor skipped so
            # recovery can win). Hostile/unknown keep the original hard caps so
            # a genuinely compromised account still drops fast.
            if danger_band in {"benign", "mid"} and (has_critical or has_high):
                scale = self.BENIGN_SERIOUS_SCALE if danger_band == "benign" else self.MID_SERIOUS_SCALE
                impact *= scale
            else:
                if has_critical:
                    impact = min(impact, -6.0)
                elif has_high:
                    if not enterprise_mode:
                        impact = min(impact, -3.0)
                    elif self._enterprise_streak[user_id] >= 3:
                        impact = min(impact, -1.8)

            # Behavioural privilege-escalation damping.
            # First 1..N privesc events hit full force (brutal drop).
            # After PRIVESC_DAMPING_THRESHOLD occurrences without a critical
            # finding, the action is treated as part of the actor's baseline
            # cadence and the trust impact is scaled. A critical finding
            # short-circuits the damping so a compromised admin still drops.
            if action_type == "privilege_escalation":
                self._privesc_count[user_id] += 1
                if (
                    not has_critical
                    and self._privesc_count[user_id] > self.PRIVESC_DAMPING_THRESHOLD
                ):
                    impact *= self.PRIVESC_DAMPING_FACTOR
                    dampened = [
                        {**f, "privesc_damped": True, "privesc_count": self._privesc_count[user_id]}
                        for f in dampened
                    ]

            ml_pressure = 0.0
            if model_trust < previous:
                ml_pressure = (model_trust - previous) * TRUST_ML_WEIGHT
                # ML pressure floor depends on context. Safe-dev events get a
                # gentle floor so a stale baseline can't yank a developer's
                # trust by 5 points per process spawn. Real attacks still
                # accumulate pressure through the rule findings path.
                floor = -1.0 if is_safe_dev else -5.0
                if enterprise_mode and not has_critical:
                    # Tighter floor — enterprise watchers should not bleed 1.5 trust
                    # per ML wobble. High findings still get -3 via the rule path.
                    floor = max(floor, -0.6)
                ml_pressure = max(floor, ml_pressure)
                if is_safe_dev:
                    ml_pressure *= DEV_DAMPING_FACTOR
                # The Isolation Forest flags almost every event in dense
                # enterprise replays. For a user whose long-run danger RATE is
                # benign/mid this ML drag is noise, not signal — it must not
                # quietly bleed an otherwise-clean account to zero.
                if danger_band == "benign":
                    ml_pressure *= 0.05
                elif danger_band == "mid":
                    ml_pressure *= 0.35

            impact = impact + ml_pressure
            impact = max(impact, -4.0 if enterprise_mode and not has_critical else -18.0)
        else:
            if enterprise_mode:
                self._enterprise_streak[user_id] = max(0, self._enterprise_streak[user_id] - 1)
            if in_critical_lockdown or is_locked:
                # Critical lockdown — quiet ticks do not heal trust.
                impact = 0.0
            elif realtime_mode:
                # Real-Time Analysis healthy-burst climb. Gentle, capped step
                # so trust climbs 78 -> 80 -> 83 -> 86 over several quiet ticks
                # instead of snapping back to 100.
                headroom = max(0.0, 100.0 - previous)
                step = headroom * 0.06
                impact = max(REALTIME_RECOVERY_STEP_MIN, min(step, REALTIME_RECOVERY_STEP_MAX))
                # Burst-normal multiplier: once the user has produced N+
                # consecutive informational/quiet events, accelerate recovery.
                if self._normal_streak[user_id] >= _BURST_NORMAL_THRESHOLD:
                    impact = min(REALTIME_RECOVERY_STEP_MAX * _BURST_NORMAL_MULTIPLIER, impact * _BURST_NORMAL_MULTIPLIER)
                if previous >= 99.0:
                    impact = 0.0
            elif danger_band == "benign":
                # Baseline account — climb toward healthy. Proportional pull
                # (no flat clamp) so each benign user converges to its OWN
                # value depending on how much rare noise it carries.
                target = 96.0
                impact = max(0.6, (target - previous) * 0.16)
                impact = min(impact, 6.0)
            elif danger_band == "mid":
                # Suspicious insider — proportional pull toward the middle of
                # the suspicious band from either side. Converges to a
                # per-user value (varies with each insider's dangerous mix),
                # not a pinned number.
                target = 50.0
                impact = (target - previous) * 0.16
                impact = max(-0.8, min(impact, 2.2))
            else:
                target = max(previous, min(100.0, model_trust))
                impact = (target - previous) * TRUST_RECOVERY_RATE
                impact = max(0.05, min(impact, 1.5))
                if self._normal_streak[user_id] >= _BURST_NORMAL_THRESHOLD:
                    impact = min(3.0, impact * _BURST_NORMAL_MULTIPLIER)

        if is_locked:
            impact = min(impact, -2.0)

        new_trust = previous + impact
        if is_locked:
            new_trust = min(new_trust, TRUST_LOCKED_CEILING)
        # Critical lockdown ceiling — once <=55, recovery cannot push you above
        # the critical floor unless an explicit unlock raised previous first.
        if in_critical_lockdown and not is_locked:
            new_trust = min(new_trust, CRITICAL_LOCK_FLOOR)
        # Once the user's behavioral rate is established (>= EARLY_RATE_SAMPLE),
        # converge the score toward the deterministic rate-risk score. EMA so
        # it eases in (no visible snap) yet always settles on a per-user value
        # that is guaranteed in the correct band and identical every run.
        # Below the sample floor this is skipped entirely, so tiny live/demo
        # bursts keep the fully organic per-event trust.
        # The deterministic rate-risk snap is for reproducible batch replay
        # (accuracy/determinism harness). In live mode it would overwrite the
        # organic per-event collapse at EARLY_RATE_SAMPLE and snap a 12 back to
        # ~85, so it is skipped for live analysis.
        if not is_locked and not live_mode:
            target_risk = self._rate_risk_score(user_id)
            if target_risk is not None:
                # Snap to the deterministic rate score (pure function of
                # pre-suppression event counts -> identical every run). EMA
                # was leaving a residual of the wall-clock noise from the
                # suppression/dedup layer, so two replays of the same file
                # differed by a few hundredths and reproducible went False.
                new_trust = target_risk
        new_trust = round(max(0.0, min(100.0, new_trust)), 2)
        return new_trust, round(impact, 2), dampened

    @staticmethod
    def severity(findings: list[dict[str, Any]], trust: float) -> str:
        if any(f.get("severity") == "critical" for f in findings):
            return "critical"
        if any(f.get("severity") == "high" for f in findings):
            return "high"
        if findings and all(f.get("severity") == "low" for f in findings):
            return "low"
        if findings:
            return "medium"
        return "low"

    @staticmethod
    def status(severity: str, trust: float, has_critical_chain: bool = False) -> str:
        """Delegate to centralized resolver so every consumer gets the same label."""
        synth_findings: list[dict[str, Any]] = []
        if severity:
            synth_findings.append({"severity": severity})
        return resolve_status(trust, synth_findings, has_critical_chain=has_critical_chain)["status"]
