import { useMemo } from 'react';

// Threat heatmap: action_type x time-bucket grid, color-coded by max severity.

const SEV_RANK = { 'Normal': 0, 'Suspicious': 1, 'CRITICAL THREAT': 2 };

export function Heatmap({ events = [], buckets = 12 }) {
  if (!events.length) {
    return <div className="rounded-xl border border-border/60 bg-card/40 p-4 text-sm text-muted-foreground">No events to heatmap.</div>;
  }
  const grid = useMemo(() => {
    const now = Date.now();
    const oldest = Math.min(...events.map((e) => new Date(e.timestamp).getTime() || now));
    const span = Math.max(60_000, now - oldest);
    const bucketMs = span / buckets;

    const actions = Array.from(new Set(events.map((e) => e.feature_vector?.action_type || 'unknown'))).slice(0, 12);
    const nextGrid = actions.map((act) => ({
      action: act,
      cells: Array.from({ length: buckets }, () => ({ count: 0, sev: 0 })),
    }));

    for (const e of events) {
      const t = new Date(e.timestamp).getTime() || now;
      const idx = Math.min(buckets - 1, Math.max(0, Math.floor((t - oldest) / bucketMs)));
      const action = e.feature_vector?.action_type || 'unknown';
      const row = nextGrid.find((r) => r.action === action);
      if (!row) continue;
      row.cells[idx].count += 1;
      row.cells[idx].sev = Math.max(row.cells[idx].sev, SEV_RANK[e.status] ?? 0);
    }

    return nextGrid;
  }, [events, buckets]);

  return (
    <div className="rounded-xl border border-border/60 bg-card/40 p-4">
      <div className="grid gap-3 text-xs lg:grid-cols-[180px_1fr]">
        <div className="flex flex-col gap-1 text-muted-foreground">
          {grid.map((r) => <div key={r.action} className="truncate font-mono">{r.action}</div>)}
        </div>
        <div>
          <div className="grid gap-1" style={{ gridTemplateColumns: `repeat(${buckets}, minmax(0,1fr))` }}>
            {grid.flatMap((r) => r.cells.map((c, i) => (
              <div
                key={`${r.action}-${i}`}
                title={`${r.action} · ${c.count} events`}
                className="h-4 rounded-sm"
                style={{ background: cellColor(c.sev, c.count) }}
              />
            )))}
          </div>
          <div className="mt-2 flex items-center gap-2 text-[10px] uppercase tracking-[0.2em] text-muted-foreground">
            <span>oldest</span>
            <span className="flex-1 border-t border-dashed border-border/60" />
            <span>now</span>
          </div>
        </div>
      </div>
    </div>
  );
}

function cellColor(sev, count) {
  if (count === 0) return 'rgba(148,163,184,0.06)';
  const intensity = Math.min(0.85, 0.18 + count * 0.08);
  if (sev >= 2) return `rgba(244,63,94,${intensity})`;
  if (sev >= 1) return `rgba(251,191,36,${Math.max(0.25, intensity)})`;
  return `rgba(34,211,238,${Math.max(0.18, intensity)})`;
}
