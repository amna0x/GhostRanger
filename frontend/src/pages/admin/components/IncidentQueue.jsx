import { useMemo, useState } from 'react';
import { Alert } from '../../../components/icons.jsx';
import { TONE_BADGE } from '../../../lib/theme.js';
import { formatUserHandle } from '../../../lib/labels.js';

// Group identical alerts so a 30-row wall of "process_spawn / off-hours" collapses
// into one card with a count chip. Bucket key = action+status+reason+user.
function groupAlerts(alerts) {
  const buckets = new Map();
  for (const a of alerts) {
    if (a.status !== 'CRITICAL THREAT' && a.status !== 'Suspicious') continue;
    const reason = (a.reasons || [])[0] || 'rule fired';
    const key = `${a.user_id}|${a.feature_vector?.action_type}|${a.status}|${reason}`;
    const existing = buckets.get(key);
    if (existing) {
      existing.count += 1;
      // Keep most recent representative.
      if (a.timestamp > existing.latest.timestamp) existing.latest = a;
    } else {
      buckets.set(key, { latest: a, count: 1 });
    }
  }
  return Array.from(buckets.values())
    .sort((x, y) => (y.latest.timestamp || '').localeCompare(x.latest.timestamp || ''))
    .slice(0, 12);
}

export function IncidentQueue({ alerts = [], onSelect }) {
  const [dismissed, setDismissed] = useState(() => new Set());
  const visible = useMemo(
    () => groupAlerts(alerts).filter(({ latest }) => !dismissed.has(latest.event_id)),
    [alerts, dismissed],
  );
  if (visible.length === 0) {
    return (
      <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-sm text-emerald-700 dark:text-emerald-200">
        No active incidents. Posture nominal.
      </div>
    );
  }
  const dismiss = (id) => setDismissed((prev) => {
    const next = new Set(prev);
    next.add(id);
    return next;
  });
  return (
    <ul className="space-y-2">
      {visible.map(({ latest: a, count }) => {
        const toneKey = a.status === 'CRITICAL THREAT' ? 'danger' : 'watch';
        const reason = (a.reasons || [])[0] || 'Behavior outside baseline.';
        return (
          <li key={a.event_id}>
            <div className={`relative rounded-xl border px-3 py-2 transition hover:translate-x-[2px] ${TONE_BADGE[toneKey]}`}>
              <button
                type="button"
                onClick={() => onSelect?.(a)}
                className="block w-full pr-8 text-left"
              >
                <div className="flex items-center justify-between gap-3 text-xs">
                  <span className="flex items-center gap-2 font-mono">
                    <Alert className="h-3.5 w-3.5" />
                    {a.feature_vector?.action_type}
                    {count > 1 && (
                      <span className="rounded-full border border-border/70 bg-background/70 px-1.5 py-0.5 text-[10px] uppercase tracking-[0.2em]">
                        ×{count}
                      </span>
                    )}
                  </span>
                  <span className="text-[10px] uppercase tracking-[0.2em]">{a.status}</span>
                </div>
                <p className="mt-1 truncate text-sm text-foreground">{reason}</p>
                <p className="mt-1 text-[11px] text-muted-foreground">
                  {formatUserHandle(a.user_id)} · {a.hostname || a.device_id || 'endpoint'} · {new Date(a.timestamp).toLocaleTimeString()}
                </p>
              </button>
              <button
                type="button"
                onClick={(e) => { e.stopPropagation(); dismiss(a.event_id); }}
                aria-label="Dismiss incident notification"
                className="absolute right-2 top-2 grid h-6 w-6 place-items-center rounded-full border border-border/60 bg-card/40 text-foreground/70 transition hover:bg-card/70 hover:text-foreground"
              >
                <span className="text-sm leading-none">×</span>
              </button>
            </div>
          </li>
        );
      })}
    </ul>
  );
}
