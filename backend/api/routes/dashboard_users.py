from __future__ import annotations

from backend.app_context import dataset_manager, telemetry


_LIVE_MODES = {"Live Monitoring Mode", "Real-Time Analysis", "Hybrid Mode"}


def local_principals() -> list[str]:
    """Return visible local principals for dashboard selectors.

    Uses telemetry's local-account enumeration when available, with a safe
    fallback to the telemetry runtime user.
    """
    try:
        principals = telemetry.local_principals(refresh=True)
        if principals:
            return principals
    except Exception:
        pass
    username = telemetry.status().get("username")
    return [username] if username else []


def resolve_dashboard_user_ids(mode: str) -> list[str]:
    principals = local_principals()
    if mode in _LIVE_MODES:
        return principals

    dataset_users = dataset_manager.active_users() or []
    existing = set(dataset_users)
    extras = [u for u in principals if u not in existing]
    return dataset_users + extras
