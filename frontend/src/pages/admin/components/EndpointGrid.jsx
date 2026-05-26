import { useEffect, useRef, useState } from 'react';
import { api } from '../../../api/client.js';
import { Cpu, Pulse, Shield, Users } from '../../../components/icons.jsx';

const HEALTH_TONES = {
  online: 'border-emerald-500/35 bg-emerald-500/10 text-emerald-700 dark:text-emerald-100',
  stale: 'border-amber-500/35 bg-amber-500/10 text-amber-700 dark:text-amber-100',
  offline: 'border-destructive/35 bg-destructive/10 text-destructive dark:text-rose-100',
};

const HEALTH_DOTS = {
  online: 'bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.7)]',
  stale: 'bg-amber-400 shadow-[0_0_10px_rgba(245,158,11,0.7)]',
  offline: 'bg-rose-400 shadow-[0_0_10px_rgba(244,63,94,0.7)]',
};

export function EndpointGrid({ onSelect }) {
  const [data, setData] = useState({ endpoints: [], summary: null });
  const [error, setError] = useState(null);
  const lastSignatureRef = useRef('');

  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const payload = await api.listEndpoints();
        if (alive) {
          const nextSignature = endpointSignature(payload);
          if (nextSignature !== lastSignatureRef.current) {
            lastSignatureRef.current = nextSignature;
            setData(payload);
          }
          setError(null);
        }
      } catch (e) {
        if (alive) setError(e.message);
      }
    };
    tick();
    const id = setInterval(tick, 5000);
    return () => { alive = false; clearInterval(id); };
  }, []);

  const endpoints = data.endpoints || [];
  const summary = data.summary;

  return (
    <div className="grid gap-4">
      {summary && (
        <section className="grid gap-3 md:grid-cols-5">
          <SummaryCard label="Total" value={summary.total} icon={<Cpu className="h-4 w-4" />} />
          <SummaryCard label="Online" value={summary.online} tone="safe" icon={<Pulse className="h-4 w-4" />} />
          <SummaryCard label="Stale" value={summary.stale} tone="watch" icon={<Pulse className="h-4 w-4" />} />
          <SummaryCard label="Offline" value={summary.offline} tone="danger" icon={<Pulse className="h-4 w-4" />} />
          <SummaryCard label="Open Alerts" value={summary.open_alerts} tone="watch" icon={<Shield className="h-4 w-4" />} />
        </section>
      )}

      {error && (
        <div className="rounded-xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive dark:text-rose-100">
          Endpoint feed error: {error}
        </div>
      )}

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {endpoints.length === 0 && !error && (
          <div className="col-span-full rounded-xl border border-border/60 bg-card/40 p-4 text-sm text-muted-foreground">
            No endpoints registered yet — telemetry warming up.
          </div>
        )}
        {endpoints.map((ep) => (
          <EndpointCard key={ep.device_id} endpoint={ep} onSelect={onSelect} />
        ))}
      </div>
    </div>
  );
}

function EndpointCard({ endpoint, onSelect }) {
  const tone = HEALTH_TONES[endpoint.health] || HEALTH_TONES.offline;
  const dot = HEALTH_DOTS[endpoint.health] || HEALTH_DOTS.offline;
  const trustTone = endpoint.trust_score > 90
    ? 'text-emerald-700 dark:text-emerald-200'
    : endpoint.trust_score > 60
      ? 'text-amber-700 dark:text-amber-200'
      : 'text-destructive dark:text-rose-200';

  return (
    <button
      type="button"
      onClick={() => onSelect?.(endpoint)}
      className={`text-left rounded-2xl border p-4 transition hover:border-cyan-300/40 hover:bg-cyan-300/[0.04] ${tone}`}
    >
      <div className="flex items-center gap-3">
        <span className={`h-2.5 w-2.5 rounded-full ${dot}`} />
        <div className="min-w-0 flex-1">
          <p className="font-display text-base text-foreground truncate">{endpoint.hostname}</p>
          <p className="text-[11px] uppercase tracking-[0.22em] text-muted-foreground truncate">
            {endpoint.username} · {endpoint.os}
          </p>
        </div>
        <span className={`rounded-full border border-border/60 bg-background/70 px-2 py-0.5 text-[10px] uppercase tracking-[0.18em] ${trustTone}`}>
          trust {endpoint.trust_score}
        </span>
      </div>
      <div className="mt-3 grid grid-cols-3 gap-2 text-[11px] text-foreground/85">
        <Stat label="alerts" value={endpoint.active_alerts} highlight={endpoint.active_alerts > 0} />
        <Stat label="incidents" value={endpoint.active_incidents} highlight={endpoint.active_incidents > 0} />
        <Stat label="evt/min" value={endpoint.telemetry_rate_per_min} />
      </div>
      <p className="mt-3 text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
        {endpoint.ip_address} · last seen {formatLastSeen(endpoint.last_seen)}
      </p>
    </button>
  );
}

function Stat({ label, value, highlight }) {
  return (
    <div className={`rounded-lg border px-2 py-1 ${highlight ? 'border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-100' : 'border-border/60 bg-card/40'}`}>
      <p className="text-[10px] uppercase tracking-[0.18em] text-muted-foreground">{label}</p>
      <p className="text-sm text-foreground">{value}</p>
    </div>
  );
}

function SummaryCard({ label, value, tone = 'info', icon }) {
  const map = {
    info: 'border-cyan-500/30 bg-cyan-500/10 text-cyan-700 dark:text-cyan-100',
    safe: 'border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-100',
    watch: 'border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-100',
    danger: 'border-destructive/30 bg-destructive/10 text-destructive dark:text-rose-100',
  };
  return (
    <div className={`rounded-xl border p-3 ${map[tone]}`}>
      <div className="flex items-center gap-2 text-[10px] uppercase tracking-[0.22em]">
        {icon}
        <span>{label}</span>
      </div>
      <p className="mt-1 font-display text-2xl text-foreground">{value}</p>
    </div>
  );
}

function formatLastSeen(ts) {
  if (!ts) return 'never';
  const delta = Date.now() / 1000 - ts;
  if (delta < 5) return 'just now';
  if (delta < 60) return `${Math.round(delta)}s ago`;
  if (delta < 3600) return `${Math.round(delta / 60)}m ago`;
  return `${Math.round(delta / 3600)}h ago`;
}

function endpointSignature(payload) {
  const summary = payload?.summary || {};
  const endpoints = payload?.endpoints || [];
  return [
    summary.total ?? '',
    summary.online ?? '',
    summary.stale ?? '',
    summary.offline ?? '',
    summary.open_alerts ?? '',
    ...endpoints.map((ep) => [
      ep.device_id,
      ep.health,
      ep.trust_score,
      ep.active_alerts,
      ep.active_incidents,
      ep.telemetry_rate_per_min,
      ep.last_seen,
    ].join(':')),
  ].join('|');
}
