import { Shield, TrendDown, Radar, Bolt, Cpu } from './icons.jsx';
import { bandFor } from '../lib/severity.js';

// Idle uses the theme-aware --trust-idle var: orange on dark, deepest
// burnt-coffee on light. Severity tones stay pinned to the SOC palette.
const toneMap = {
  'CRITICAL THREAT': { color: 'hsl(352 78% 60%)', label: 'Immediate containment required' },
  Suspicious: { color: 'hsl(38 92% 60%)', label: 'Behavior drift detected' },
  Normal: { color: 'hsl(160 60% 55%)', label: 'Behavior aligned with baseline' },
  'Awaiting activity': { color: 'hsl(var(--trust-idle))', label: 'Waiting for simulation telemetry' },
};

const TOP_MODES = ['Demo Mode', 'Enterprise Mode'];
const ENTERPRISE_SUBMODES = [
  { id: 'Enterprise Mode', label: 'Log Input' },
  { id: 'Real-Time Analysis', label: 'Real-Time Analysis' },
];

export function TrustCommandCenter({
  trust,
  simulation,
  activeTiles,
  mode,
  onModeChange,
  users = [],
  selectedUser,
  onSelectUser,
  analystStarted = false,
}) {
  const isEnterprise = mode === 'Enterprise Mode' || mode === 'Real-Time Analysis';
  const topMode = isEnterprise ? 'Enterprise Mode' : 'Demo Mode';
  const focusUser = selectedUser || trust?.focus_user || 'ghost_01';
  const userOptions = users.length
    ? users.map((u) => u.user_id)
    : Array.from({ length: 10 }, (_, i) => `ghost_${String(i + 1).padStart(2, '0')}`);
  if (!userOptions.includes(focusUser)) userOptions.unshift(focusUser);
  const ghostLabel = (uid) => {
    const m = /ghost_?0*(\d+)/i.exec(uid || '');
    if (m) return `GhostUser ${m[1]}`;
    return (uid || 'unknown').toUpperCase();
  };
  const ghostHandle = (uid) => {
    const m = /ghost_?0*(\d+)/i.exec(uid || '');
    if (m) return `ghostuser_${String(m[1]).padStart(2, '0')}`;
    return (uid || 'unknown').toLowerCase();
  };
  const score = trust?.trust_score ?? 100;
  // Trust card status is driven purely by the configured band thresholds
  // (Normal > 90, Suspicious 60–90, Critical ≤ 60). Per-event rule severity
  // bumps still drive incident toasts + alert queue, but the headline trust
  // gauge mirrors the score so analysts don't see a 98.5 reading labelled
  // "Suspicious".
  const bandStatus = bandFor(score)?.short ?? 'Normal';
  // Trust ring stays in idle tone until the analyst hits Start in this tab
  // session. Hard reload + mode switch both clear `analystStarted` upstream,
  // so the ring snaps back to idle even if the backend still reports a
  // running sim.
  const status = analystStarted ? bandStatus : 'Awaiting activity';
  const tone = toneMap[status] ?? toneMap.Normal;
  const radius = 104;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (score / 100) * circumference;

  return (
    <section className="panel overflow-hidden">
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_left,hsl(var(--foreground)/0.10),transparent_38%),radial-gradient(circle_at_78%_18%,hsl(var(--foreground)/0.06),transparent_28%)]" />
      <div className="relative flex flex-col gap-8">
        <div className="mx-auto flex w-full max-w-[460px] flex-col items-center justify-center rounded-[2rem] border border-border/60 bg-card/60 p-5 sm:p-6">
          <div className="mb-4 flex items-center gap-2 text-xs uppercase tracking-[0.28em] text-muted-foreground">
            <Shield className="h-4 w-4" />
            Trust Score
          </div>
          <div className="relative aspect-square w-[min(70vw,18rem)]">
            <svg className="h-full w-full -rotate-90" viewBox="0 0 260 260">
              <circle cx="130" cy="130" r={radius} stroke="hsl(var(--foreground) / 0.12)" strokeWidth="18" fill="none" />
              <circle
                cx="130"
                cy="130"
                r={radius}
                stroke={tone.color}
                strokeWidth="18"
                fill="none"
                strokeDasharray={circumference}
                strokeDashoffset={offset}
                strokeLinecap="round"
                style={{ transition: 'stroke-dashoffset 700ms ease, stroke 400ms ease' }}
              />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <div className="font-display text-[clamp(2.25rem,9vw,4rem)] leading-none text-foreground">{score.toFixed(1)}</div>
              <div className="mt-2 text-[11px] uppercase tracking-[0.34em] text-center px-4" style={{ color: tone.color }}>
                {status}
              </div>
            </div>
          </div>
          <p className="mt-4 text-center text-sm text-muted-foreground">{tone.label}</p>
        </div>

        <div className="flex min-w-0 flex-1 flex-col gap-5 border-t border-border/40 pt-6">
          <div>
            <div className="flex flex-col gap-3 pb-2 lg:flex-row lg:items-start lg:justify-between">
              <p className="text-[11px] uppercase tracking-[0.34em] text-muted-foreground">Monitored Identity</p>
              <div className="flex flex-col items-end gap-2">
                <div className="flex min-w-0 flex-wrap gap-2 rounded-full border border-border/60 bg-card/40 p-1.5">
                  {TOP_MODES.map((m) => (
                    <button
                      key={m}
                      onClick={() => onModeChange?.(m === 'Enterprise Mode' ? 'Enterprise Mode' : 'Demo Mode')}
                      className={`rounded-full px-3 py-1.5 text-[10px] uppercase tracking-[0.1em] transition-colors whitespace-nowrap ${
                        topMode === m
                          ? 'bg-foreground/10 text-foreground shadow-sm'
                          : 'text-muted-foreground hover:bg-card/80 hover:text-foreground'
                      }`}
                    >
                      {m}
                    </button>
                  ))}
                </div>
                <div
                  className={`flex flex-wrap gap-2 rounded-full border border-border/60 bg-card/30 p-1.5 transition-opacity duration-200 ${
                    isEnterprise ? 'opacity-100' : 'opacity-50'
                  }`}
                  aria-disabled={!isEnterprise}
                  title={!isEnterprise ? 'Switch to Enterprise Mode to enable' : undefined}
                >
                  {ENTERPRISE_SUBMODES.map((sm) => {
                    const isActive = isEnterprise && mode === sm.id;
                    return (
                      <button
                        key={sm.id}
                        onClick={() => isEnterprise && onModeChange?.(sm.id)}
                        disabled={!isEnterprise}
                        className={`rounded-full px-3 py-1 text-[10px] uppercase tracking-[0.1em] transition-colors whitespace-nowrap disabled:cursor-not-allowed ${
                          isActive
                            ? 'bg-primary/15 text-primary shadow-sm'
                            : isEnterprise
                              ? 'text-muted-foreground hover:bg-card/80 hover:text-foreground'
                              : 'text-muted-foreground/50'
                        }`}
                      >
                        {sm.label}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-3">
              <h2 className="font-display text-3xl text-foreground sm:text-4xl">
                {ghostLabel(focusUser)}
              </h2>
              <select
                value={focusUser}
                onChange={(e) => onSelectUser?.(e.target.value)}
                className="rounded-full border border-border/60 bg-card/40 px-3 py-1.5 text-xs uppercase tracking-[0.16em] text-muted-foreground hover:text-foreground focus:outline-none focus:ring-2 focus:ring-primary/40"
                aria-label="Switch ghost user"
              >
                {userOptions.map((uid) => (
                  <option key={uid} value={uid}>{ghostLabel(uid)} ({ghostHandle(uid)})</option>
                ))}
              </select>
            </div>
            <p className="mt-3 max-w-2xl text-sm leading-6 text-muted-foreground sm:text-[15px]">
              {mode === 'Demo Mode' && 'The demo starts with low-friction employee behavior, then escalates into off-hours access, sensitive downloads, and irregular sessions.'}
              {mode === 'Enterprise Mode' && 'Enterprise Log Input. Upload event logs for batch scoring — trust drops slowly unless a high or critical finding lands.'}
              {mode === 'Real-Time Analysis' && 'Enterprise Real-Time. Live endpoint telemetry under enterprise damping — only confirmed escalation pulls trust down sharply.'}
              {' '}Isolation Forest scores the deviation in real time.
            </p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 2xl:grid-cols-3">
            <SignalCard
              icon={<TrendDown className="h-4 w-4" />}
              label="Worst Trust"
              value={trust?.min_trust != null ? `${trust.min_trust.toFixed(1)}` : '--'}
            />
            <SignalCard
              icon={<Radar className="h-4 w-4" />}
              label="Avg Trust"
              value={trust?.avg_trust != null ? `${trust.avg_trust.toFixed(1)}` : '--'}
            />
            <SignalCard
              icon={<Shield className="h-4 w-4" />}
              label="Active Risk Tiles"
              value={`${activeTiles ?? 0}/6`}
            />
          </div>

          <div className="rounded-3xl border border-border/60 bg-card/50 p-5">
            <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
              <div>
                <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">Demo Flow</p>
                <p className="mt-2 max-w-2xl text-sm leading-6 text-foreground/90">
                  {simulation?.running
                    ? `Phase: ${simulation.phase}. Current anomaly injection ${Math.round((simulation.current_anomaly_pct ?? 0) * 100)}%.`
                    : 'Start the simulation to stream normal activity first, then progressively inject insider-style anomalies.'}
                </p>
              </div>
              <div className="grid gap-2 text-xs text-muted-foreground md:text-right">
                <span>{simulation?.events_emitted ?? 0} events emitted</span>
                <span>{simulation?.remaining_sec ?? 0}s remaining</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}

function SignalCard({ icon, label, value }) {
  return (
    <div className="min-w-0 rounded-3xl border border-border/60 bg-card/40 p-4">
      <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.28em] text-muted-foreground">
        {icon}
        <span className="truncate">{label}</span>
      </div>
      <div
        className="mt-3 truncate font-display leading-tight text-foreground"
        style={{ fontSize: 'clamp(1.05rem, 3.4vw, 1.85rem)' }}
        title={String(value)}
      >
        {value}
      </div>
    </div>
  );
}
