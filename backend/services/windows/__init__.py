"""Windows-specific telemetry sources. Re-exports from backend.services
modules until full restructure lands."""
from backend.services.eventlog_reader import EventLogReader  # noqa: F401
from backend.services.firewall_monitor import FirewallMonitor  # noqa: F401

__all__ = ["EventLogReader", "FirewallMonitor"]
