import { Bolt, Pause, Pulse } from './icons.jsx';

export function SimulationControl({ simulation, busy, onStart, onStop, onReset, onRestart }) {
  const running = !!simulation?.running;
  const hasEvents = (simulation?.events_emitted ?? 0) > 0;

  return (
    <section className="panel flex flex-col gap-5">
      <div>
        <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">Simulation Engine</p>
        <h2 className="mt-2 font-display text-3xl text-foreground">Behavior escalation control</h2>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        <Kpi label="Tick Rate" value={`${simulation?.tick_ms ?? 850} ms`} />
        <Kpi label="Anomaly Ramp" value={`${Math.round((simulation?.current_anomaly_pct ?? 0) * 100)}%`} />
        <Kpi label="Duration" value={`${simulation?.duration_sec ?? 45}s`} />
      </div>

      <div className="overflow-hidden rounded-3xl border border-border/60 bg-card/40">
        <div className="h-2 w-full bg-muted/40">
          <div
            className="h-full bg-[linear-gradient(90deg,hsl(var(--foreground)/0.15),hsl(var(--foreground)/0.85))] transition-all duration-500"
            style={{
              width: `${simulation?.duration_sec ? Math.min(100, (simulation.elapsed_sec / simulation.duration_sec) * 100) : 0}%`,
            }}
          />
        </div>
        <div className="grid gap-3 p-5 text-sm text-muted-foreground">
          <p>
            {running
              ? 'Normal usage is giving way to off-hours access, shortened sessions, and high-value file movement.'
              : hasEvents
                ? 'Simulation paused. Hit Restart for a fresh run, or Reset to wipe history.'
                : 'Start the sequence to demonstrate gradual trust degradation and linked breach-intelligence activation.'}
          </p>
          <div className="flex flex-wrap gap-3">
            <button className="primary-button" disabled={busy || running} onClick={onStart}>
              <Bolt className="h-4 w-4" />
              Start
            </button>
            <button className="secondary-button" disabled={busy || !running} onClick={onStop} data-dashboard-hover>
              <Pause className="h-4 w-4" />
              Stop
            </button>
            <button
              className="secondary-button"
              disabled={busy}
              onClick={onRestart}
              title="Stop, wipe history, then start a fresh run"
              data-dashboard-hover
            >
              <Pulse className="h-4 w-4" />
              Restart
            </button>
            <button
              className="secondary-button"
              disabled={busy || (!hasEvents && !running)}
              onClick={onReset}
              title="Stop simulation and clear all detector state"
              data-dashboard-hover
            >
              Reset
            </button>
          </div>
        </div>
      </div>

      <div className="rounded-3xl border border-border/60 bg-card/50 p-5">
        <div className="flex items-start gap-3">
          <Pulse className="mt-0.5 h-4 w-4 text-muted-foreground" />
          <div>
            <p className="text-sm text-foreground">Breach narrative</p>
            <p className="mt-2 text-sm leading-6 text-muted-foreground">
              Stage 1 stabilizes trust. Stage 2 injects login drift. Stage 3 increases privileged downloads and unusual
              access patterns, lighting multiple risk tiles for a boardroom-friendly cyber story.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}

function Kpi({ label, value }) {
  return (
    <div className="rounded-3xl border border-border/60 bg-card/40 p-4">
      <p className="text-[11px] uppercase tracking-[0.28em] text-muted-foreground">{label}</p>
      <p className="mt-2 font-display text-2xl text-foreground">{value}</p>
    </div>
  );
}
