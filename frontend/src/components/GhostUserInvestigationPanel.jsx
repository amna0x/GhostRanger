import { useMemo, useState } from 'react';
import { formatUserHandle } from '../lib/labels.js';

const STATUS_TONE = {
  Normal: 'border-emerald-300/30 bg-emerald-300/[0.04] text-emerald-200',
  Suspicious: 'border-amber-300/30 bg-amber-300/[0.06] text-amber-200',
  'CRITICAL THREAT': 'border-rose-400/30 bg-rose-400/[0.06] text-rose-200',
  Locked: 'border-rose-500/40 bg-rose-500/[0.08] text-rose-100',
};

function fmtTimestamp(ts) {
  if (!ts) return '—';
  try { return new Date(ts).toLocaleString(); } catch { return ts; }
}

export function GhostUserInvestigationPanel({ users = [], activity = [], onSelectUser, selectedUser }) {
  const [openUser, setOpenUser] = useState(selectedUser || users[0]?.user_id || null);
  const [openEvent, setOpenEvent] = useState(null);

  // Roster derives dynamically from the snapshot's user list — no hardcoded
  // ghost_0X assumptions. If the active dataset has 25 users, all 25 render.
  const roster = useMemo(() => users.slice(), [users]);

  const eventsByUser = useMemo(() => {
    const map = new Map();
    for (const e of activity) {
      const uid = e.user_id;
      if (!uid) continue;
      if (!map.has(uid)) map.set(uid, []);
      map.get(uid).push(e);
    }
    return map;
  }, [activity]);

  const handleSelect = (uid) => {
    setOpenUser(uid);
    setOpenEvent(null);
    onSelectUser?.(uid);
  };

  const focusUserSummary = roster.find((u) => u.user_id === openUser) || roster[0];
  const focusEvents = (focusUserSummary ? eventsByUser.get(focusUserSummary.user_id) : []) || [];
  const flaggedEvents = focusEvents.filter((e) => e.status === 'Suspicious' || e.status === 'CRITICAL THREAT');

  return (
    <section className="panel">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">Log Analysis</p>
          <h2 className="mt-1 font-display text-2xl text-foreground">Ghost user investigation</h2>
          <p className="mt-1 text-xs text-muted-foreground">Static dataset review — no live telemetry. Click a user to inspect anomalies, click an event to expand details.</p>
        </div>
        <span className="rounded-full border border-border/60 bg-card/50 px-3 py-1 text-[11px] uppercase tracking-[0.24em] text-muted-foreground">
          {roster.length} users · {activity.length} events
        </span>
      </div>

      <div className="grid gap-4 lg:grid-cols-[260px_minmax(0,1fr)]">
        <div className="space-y-1.5 max-h-[480px] overflow-y-auto pr-1">
          {roster.length === 0 && (
            <div className="rounded-xl border border-border/60 bg-card/40 p-3 text-sm text-muted-foreground">
              No users in active dataset. Upload logs or pick a built-in dataset.
            </div>
          )}
          {roster.map((u) => {
            const events = eventsByUser.get(u.user_id) || [];
            const anomalies = events.filter((e) => e.status !== 'Normal').length;
            const status = u.locked ? 'Locked' : (u.last_status || 'Awaiting activity');
            const tone = STATUS_TONE[status] || 'border-border/60 bg-card/40 text-foreground';
            const active = u.user_id === openUser;
            return (
              <button
                key={u.user_id}
                type="button"
                onClick={() => handleSelect(u.user_id)}
                className={`w-full rounded-xl border p-3 text-left transition ${tone} ${active ? 'ring-1 ring-foreground/40' : 'hover:translate-x-[2px]'}`}
              >
                <div className="flex items-center justify-between gap-3">
                  <span className="font-display text-sm text-foreground">{formatUserHandle(u.user_id)}</span>
                  <span className="text-[10px] uppercase tracking-[0.18em]">{status}</span>
                </div>
                <div className="mt-1 flex items-center justify-between text-[11px] opacity-90">
                  <span>{events.length} events · {anomalies} flagged</span>
                  <span>{u.current_trust != null ? u.current_trust.toFixed(1) : '--'}</span>
                </div>
              </button>
            );
          })}
        </div>

        <div className="space-y-3">
          {!focusUserSummary && (
            <div className="rounded-xl border border-border/60 bg-card/40 p-4 text-sm text-muted-foreground">
              Pick a user to view their suspicious + critical events.
            </div>
          )}
          {focusUserSummary && (
            <>
              <div className="rounded-2xl border border-border/60 bg-card/50 p-4">
                <p className="text-[10px] uppercase tracking-[0.28em] text-muted-foreground">Focus</p>
                <h3 className="mt-1 font-display text-xl text-foreground">{formatUserHandle(focusUserSummary.user_id)}</h3>
                <div className="mt-2 grid grid-cols-3 gap-3 text-xs">
                  <Stat label="Trust" value={focusUserSummary.current_trust != null ? focusUserSummary.current_trust.toFixed(1) : '--'} />
                  <Stat label="Events" value={focusUserSummary.events ?? focusEvents.length} />
                  <Stat label="Flagged" value={flaggedEvents.length} />
                </div>
              </div>

              <div className="rounded-2xl border border-border/60 bg-background/30 p-3">
                <p className="text-[10px] uppercase tracking-[0.28em] text-muted-foreground mb-2">Suspicious + Critical Events</p>
                {flaggedEvents.length === 0 && (
                  <p className="text-sm text-muted-foreground">No anomalies logged for this user.</p>
                )}
                <div className="space-y-1.5 max-h-[360px] overflow-y-auto pr-1">
                  {flaggedEvents.map((evt) => {
                    const open = openEvent === evt.event_id;
                    const tone = STATUS_TONE[evt.status] || STATUS_TONE.Normal;
                    return (
                      <div key={evt.event_id} className={`rounded-xl border p-2 ${tone}`}>
                        <button
                          type="button"
                          onClick={() => setOpenEvent(open ? null : evt.event_id)}
                          className="flex w-full items-center gap-3 text-left"
                          aria-expanded={open}
                        >
                          <span className="text-foreground/80" style={{ transform: open ? 'rotate(90deg)' : 'rotate(0)', display: 'inline-block', transition: 'transform 200ms' }}>▶</span>
                          <span className="text-[11px] opacity-80">{new Date(evt.timestamp).toLocaleTimeString?.() || evt.timestamp}</span>
                          <span className="font-display text-sm text-foreground truncate">{evt.feature_vector?.action_type || evt.event_type}</span>
                          <span className="ml-auto text-[10px] uppercase tracking-[0.2em]">{evt.status}</span>
                          <span className="text-[11px] text-foreground/85">trust {Math.round(evt.trust_score ?? 0)}</span>
                        </button>
                        {open && <EventExpansion event={evt} />}
                      </div>
                    );
                  })}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </section>
  );
}

function Stat({ label, value }) {
  return (
    <div className="rounded-lg border border-border/60 bg-background/40 px-2 py-1.5">
      <p className="text-[10px] uppercase tracking-[0.22em] text-muted-foreground">{label}</p>
      <p className="mt-0.5 font-display text-base text-foreground">{value}</p>
    </div>
  );
}

function EventExpansion({ event }) {
  const fv = event.feature_vector ?? {};
  const meta = event.metadata ?? {};
  const rules = event.rules ?? [];
  const reasons = event.reasons ?? [];
  const correlation = event.attack_chain || meta.attack_chain;
  const recommendation = event.suggested_mitigation || rules?.[0]?.mitigation || 'Continue monitoring.';
  return (
    <div className="mt-2 space-y-2 border-t border-border/40 pt-2 text-[11px] text-foreground/90">
      <Row label="Timestamp" value={fmtTimestamp(event.timestamp)} />
      <Row label="Why flagged" value={reasons.join(' · ') || '—'} />
      <Row label="Severity" value={event.severity || '—'} />
      <Row label="Trust impact" value={event.trust_impact != null ? event.trust_impact : '—'} />
      <Row label="Affected area" value={event.impacted_system_area || '—'} />
      <Row label="Process / command" value={meta.cmdline || meta.command || meta.process_image || '—'} />
      <Row label="Hostname / IP" value={`${event.hostname || meta.hostname || '—'} · ${fv.location_ip || '—'}`} />
      {rules.length > 0 && (
        <div>
          <p className="text-[10px] uppercase tracking-[0.2em] text-muted-foreground">Rule matches</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {rules.map((r, i) => <li key={`${r.rule}-${i}`}>{r.rule}: {r.why}</li>)}
          </ul>
        </div>
      )}
      {correlation && (
        <div>
          <p className="text-[10px] uppercase tracking-[0.2em] text-muted-foreground">Correlation</p>
          <p className="mt-0.5">{correlation.name}: {correlation.explanation || 'multi-step pattern'}</p>
        </div>
      )}
      <Row label="Recommendation" value={recommendation} />
    </div>
  );
}

function Row({ label, value }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <span className="text-[10px] uppercase tracking-[0.2em] text-muted-foreground">{label}</span>
      <span className="text-right text-foreground/95 max-w-[70%] break-words">{value === '' || value == null ? '—' : String(value)}</span>
    </div>
  );
}
