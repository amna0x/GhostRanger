import { useMemo, useState } from 'react';
import { Alert } from '../../../components/icons.jsx';

const BUCKETS = [
  { key: 'critical',      label: 'Critical',      tone: 'border-destructive/40 bg-destructive/10 text-destructive dark:text-rose-100' },
  { key: 'high',          label: 'High',          tone: 'border-orange-500/40 bg-orange-500/10 text-orange-700 dark:text-orange-100' },
  { key: 'medium',        label: 'Medium',        tone: 'border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-100' },
  { key: 'low',           label: 'Low',           tone: 'border-cyan-500/40 bg-cyan-500/10 text-cyan-700 dark:text-cyan-100' },
  { key: 'informational', label: 'Informational', tone: 'border-border/60 bg-card/60 text-foreground' },
];

function severityOf(alert) {
  const sev = (alert.severity || '').toLowerCase();
  if (sev === 'critical') return 'critical';
  if (sev === 'high') return 'high';
  if (sev === 'medium') return 'medium';
  if (sev === 'low') return 'low';
  // Treat plain "Normal" + system noise as informational
  return 'informational';
}

export function AlertQueueBySeverity({ alerts, onSelect }) {
  const [active, setActive] = useState('all');
  const [dismissed, setDismissed] = useState(() => new Set());
  const dismiss = (id) => setDismissed((prev) => {
    const next = new Set(prev);
    next.add(id);
    return next;
  });
  const filteredAlerts = useMemo(
    () => (alerts || []).filter((a) => !dismissed.has(a.event_id)),
    [alerts, dismissed],
  );
  const grouped = useMemo(() => {
    const out = { critical: [], high: [], medium: [], low: [], informational: [] };
    for (const a of filteredAlerts) out[severityOf(a)].push(a);
    return out;
  }, [filteredAlerts]);

  const visible = active === 'all'
    ? filteredAlerts
    : grouped[active] || [];

  return (
    <div className="grid gap-3">
      <div className="flex flex-wrap gap-2">
        <PillButton label={`All (${(alerts || []).length})`} active={active === 'all'} onClick={() => setActive('all')} tone="border-border/60 bg-card/60 text-foreground" />
        {BUCKETS.map((b) => (
          <PillButton
            key={b.key}
            label={`${b.label} (${grouped[b.key].length})`}
            active={active === b.key}
            onClick={() => setActive(b.key)}
            tone={b.tone}
          />
        ))}
      </div>

      {visible.length === 0 && (
        <div className="rounded-xl border border-border/60 bg-card/40 p-4 text-sm text-muted-foreground">
          No alerts in this bucket.
        </div>
      )}
      <div className="grid gap-2">
        {visible.slice(0, 80).map((a) => (
          <div
            key={a.event_id}
            className="relative rounded-xl border border-border/60 bg-card/40 p-3 transition hover:border-cyan-300/30 hover:bg-cyan-300/[0.03]"
          >
            <button
              type="button"
              onClick={() => onSelect?.(a)}
              className="block w-full pr-8 text-left"
            >
              <div className="flex items-center gap-2">
                <Alert className="h-4 w-4 text-destructive dark:text-rose-200" />
                <p className="font-display text-sm text-foreground">{a.feature_vector?.action_type || a.event_type || 'event'}</p>
                <span className="ml-auto text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
                  {(a.severity || severityOf(a))} · {a.hostname || a.user_id}
                </span>
              </div>
              <p className="mt-1 text-xs text-foreground/85 line-clamp-2">
                {(a.reasons || [])[0] || a.explanation || 'no reason recorded'}
              </p>
            </button>
            <button
              type="button"
              onClick={(e) => { e.stopPropagation(); dismiss(a.event_id); }}
              aria-label="Dismiss alert"
              className="absolute right-2 top-2 grid h-6 w-6 place-items-center rounded-full border border-border/60 bg-card/40 text-foreground/70 transition hover:bg-card/70 hover:text-foreground"
            >
              <span className="text-sm leading-none">×</span>
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}

function PillButton({ label, active, onClick, tone }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`rounded-full border px-3 py-1 text-[11px] uppercase tracking-[0.2em] transition ${
        active ? `${tone} ring-1 ring-cyan-300/40` : 'border-border/60 bg-card/40 text-muted-foreground hover:text-foreground'
      }`}
    >
      {label}
    </button>
  );
}
