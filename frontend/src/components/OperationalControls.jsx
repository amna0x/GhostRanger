import { useState } from 'react';
import { api } from '../api/client.js';
import { Bolt, Pulse } from './icons.jsx';

// Mode toggle lives in the Command Deck (TrustCommandCenter). This panel stays
// focused on telemetry health + manual injection so we don't show the mode
// selector twice.
export function OperationalControls({ telemetry, simulation, busy, onRefresh, mode: dashboardMode, focusUser, showInjection = true }) {
  const [injecting, setInjecting] = useState(false);
  const isLive = dashboardMode === 'Real-Time Analysis' || dashboardMode === 'Live Monitoring Mode';
  const idle = isLive && (!telemetry?.last_event_at);

  const fire = async ({ anomaly = false, count = 1, severity = 'auto' } = {}) => {
    setInjecting(true);
    try {
      // Pin injection to the currently focused user (skip in live mode so the
      // real OS-account heuristic still wins). Otherwise the backend defaults
      // to "worst-trust user" which may not be the one the analyst is viewing,
      // so the gauge appears stuck.
      await api.simulate({ anomaly, count, severity, user_id: isLive ? undefined : focusUser });
      onRefresh?.();
    } catch (err) {
      console.error('Injection failed', err);
    } finally {
      setInjecting(false);
    }
  };

  return (
    <section className="panel flex flex-col gap-5">
      <div>
        <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">Telemetry & Injection</p>
        <h2 className="mt-2 font-display text-2xl text-foreground sm:text-3xl">System health</h2>
        <p className="mt-1 text-xs text-muted-foreground">Mode is set from the Command Deck above. This panel keeps telemetry stats and manual injection together.</p>
      </div>

      <div className="rounded-3xl border border-border/60 bg-card/40 p-5">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-sm font-semibold text-foreground flex items-center gap-2">
            <Pulse className="h-4 w-4 text-primary" />
            Telemetry Health
          </h3>
          <span className={`inline-flex items-center gap-1.5 rounded-full px-2 py-1 text-[10px] font-medium uppercase tracking-wider ${isLive && simulation?.running ? 'bg-primary/20 text-primary' : 'bg-muted/50 text-muted-foreground'}`}>
            <span className={`h-1.5 w-1.5 rounded-full ${isLive && simulation?.running ? 'bg-primary animate-pulse' : 'bg-muted-foreground'}`} />
            {isLive ? 'Live Sensor' : 'Synthetic Data'}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Stat label="Uptime" value={telemetry?.uptime_sec ? `${Math.round(telemetry.uptime_sec)}s` : '0s'} />
          <Stat label="Events" value={telemetry?.events_observed ?? 0} />
          <Stat label="Files" value={telemetry?.tracked_files ?? 0} />
          <Stat label="Sensor" value={telemetry?.eventlog?.enabled ? 'Active' : 'Standby'} />
        </div>

        {idle && simulation?.running && (
          <p className="mt-4 text-xs text-amber-500 flex items-center gap-2 bg-amber-500/10 rounded-lg p-2 border border-amber-500/20">
            <Pulse className="h-3 w-3" /> Telemetry idle. Place files in live_watch or run a process to trigger events.
          </p>
        )}
      </div>

      {showInjection && (
      <div className="rounded-3xl border border-border/60 bg-card/40 p-5">
        <h3 className="text-sm font-semibold text-foreground flex items-center gap-2 mb-4">
          <Bolt className="h-4 w-4 text-amber-500" />
          Manual Injection
        </h3>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 xl:grid-cols-4">
          <button
            disabled={busy || injecting}
            onClick={() => fire({ anomaly: false, count: 1, severity: 'normal' })}
            className="truncate rounded-lg bg-card/80 hover:bg-card border border-border/60 px-3 py-2 text-xs font-medium text-foreground transition-colors disabled:opacity-50"
            title="One healthy event. Slight trust recovery if not in Critical lockdown."
          >
            Inject 1 Normal Activity
          </button>
          <button
            disabled={busy || injecting}
            onClick={() => fire({ anomaly: false, count: 10, severity: 'normal' })}
            className="truncate rounded-lg bg-card/80 hover:bg-card border border-border/60 px-3 py-2 text-xs font-medium text-foreground transition-colors disabled:opacity-50"
            title="Burst of 10 healthy events. Trust climbs gradually."
          >
            Inject 10 Normal Activities
          </button>
          <button
            disabled={busy || injecting}
            onClick={() => fire({ anomaly: true, count: 1, severity: 'mild' })}
            className="truncate rounded-lg bg-rose-500/20 hover:bg-rose-500/30 border border-rose-500/30 px-3 py-2 text-xs font-medium text-rose-200 transition-colors disabled:opacity-50"
            title="Drops trust on the focused user."
          >
            Inject 1 Anomaly
          </button>
          <button
            disabled={busy || injecting}
            onClick={() => fire({ anomaly: true, count: 5, severity: 'chained' })}
            className="truncate rounded-lg bg-rose-500/25 hover:bg-rose-500/35 border border-rose-500/40 px-3 py-2 text-xs font-medium text-rose-200 transition-colors disabled:opacity-50"
            title="Aggressive drop. May push the user into Critical lockdown."
          >
            Inject 5 Anomalies
          </button>
        </div>
      </div>
      )}
    </section>
  );
}

function Stat({ label, value }) {
  return (
    <div className="rounded-xl border border-border/40 bg-background/40 p-3 min-w-0">
      <p className="text-[10px] uppercase tracking-[0.2em] text-muted-foreground truncate">{label}</p>
      <p className="mt-1 font-display text-xl text-foreground truncate" title={String(value)}>{value}</p>
    </div>
  );
}
