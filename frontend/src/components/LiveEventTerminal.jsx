import { useEffect, useMemo, useRef, useState } from 'react';
import { formatUserHandle } from '../lib/labels.js';

const STATUS_COLOR = {
  Normal: 'text-muted-foreground',
  Suspicious: 'text-amber-700 dark:text-amber-300',
  'CRITICAL THREAT': 'text-rose-700 dark:text-rose-300',
};

// Suspicious + Critical now ship with a saturated tint + left accent bar so an
// analyst can spot them at a glance instead of decoding subtle border opacity.
const ROW_BG = {
  Normal: 'border-border/60 bg-card/40',
  Suspicious: 'border-l-4 border-l-amber-500 border-amber-500/40 bg-amber-500/15',
  'CRITICAL THREAT': 'border-l-4 border-l-rose-500 border-rose-500/50 bg-rose-500/20 shadow-neon animate-[pulse_2s_ease-in-out_infinite]',
};

const LEGEND_DOT = {
  Normal: 'bg-foreground/30',
  Suspicious: 'bg-amber-500 shadow-[0_0_8px_rgba(245,158,11,0.7)]',
  Critical: 'bg-rose-500 shadow-[0_0_8px_rgba(244,63,94,0.75)]',
};

// Window inside which similar Normal events from the same user+ip collapse
// into a single expandable burst row. Critical / Suspicious events never
// collapse.
const BURST_WINDOW_MS = 60000;

function isLowNoise(evt) {
  const status = evt?.status ?? 'Normal';
  return status === 'Normal';
}

function burstKey(evt) {
  const action = evt?.feature_vector?.action_type ?? evt?.event_type ?? 'event';
  const ip = evt?.feature_vector?.location_ip ?? 'unknown-ip';
  return `${evt?.user_id ?? 'unknown'}::${action}::${ip}`;
}

// Collapse adjacent low-noise events that share user+action+status within the
// burst window. Critical/Suspicious always render as standalone rows.
function buildRows(activity, limit = 14) {
  const rows = [];
  for (const evt of activity) {
    if (rows.length >= limit) break;
    const head = rows[rows.length - 1];
    const tsNow = evt.timestamp ? Date.parse(evt.timestamp) : NaN;
    if (
      head?.kind === 'burst'
      && isLowNoise(evt)
      && head.key === burstKey(evt)
      && Number.isFinite(tsNow)
      && Number.isFinite(head.lastTs)
      && Math.abs(head.lastTs - tsNow) <= BURST_WINDOW_MS
    ) {
      head.events.push(evt);
      head.lastTs = tsNow;
      continue;
    }
    if (isLowNoise(evt)) {
      rows.push({
        kind: 'burst',
        key: burstKey(evt),
        events: [evt],
        lastTs: Number.isFinite(tsNow) ? tsNow : Date.now(),
      });
    } else {
      rows.push({ kind: 'event', event: evt });
    }
  }
  // Flatten any burst with only a single event back to a normal row.
  return rows.map((r) => (r.kind === 'burst' && r.events.length === 1 ? { kind: 'event', event: r.events[0] } : r));
}

export function LiveEventTerminal({ activity = [] }) {
  const rows = useMemo(() => buildRows(activity, 14), [activity]);
  const lastIdRef = useRef(null);
  const [flashId, setFlashId] = useState(null);
  const [expanded, setExpanded] = useState({});
  const [detailEvent, setDetailEvent] = useState(null);

  useEffect(() => {
    const head = activity[0];
    if (head && head.event_id !== lastIdRef.current) {
      lastIdRef.current = head.event_id;
      setFlashId(head.event_id);
      const t = setTimeout(() => setFlashId(null), 600);
      return () => clearTimeout(t);
    }
  }, [activity]);

  const toggleExpand = (key) => setExpanded((prev) => ({ ...prev, [key]: !prev[key] }));

  const hasCritical = activity.some((e) => e.status === 'CRITICAL THREAT');

  return (
    <section className="panel">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div>
          <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">Live Event Terminal</p>
          <h2 className="mt-1 font-display text-2xl text-foreground">Real-time behavior stream</h2>
        </div>
        <div className="flex items-center gap-3 text-[11px] uppercase tracking-[0.28em] text-muted-foreground">
          <Legend color={LEGEND_DOT.Normal} label="Normal" />
          <Legend color={LEGEND_DOT.Suspicious} label="Suspicious" />
          <Legend color={LEGEND_DOT.Critical} label="Critical" />
        </div>
      </div>

      <div className="rounded-3xl border border-border/60 bg-background/40 p-3 font-mono text-xs">
        {rows.length === 0 && (
          <div className="px-3 py-6 text-muted-foreground">
            <span className="text-foreground">$</span> awaiting events… Click <span className="text-foreground">Start</span> to begin streaming.
          </div>
        )}
        <div className="space-y-1.5">
          {rows.map((row, idx) => {
            if (row.kind === 'burst') {
              const isOpen = !!expanded[row.key + idx];
              const head = row.events[0];
              const status = head.status ?? 'Normal';
              return (
                <div key={`${row.key}-${idx}`} className={`rounded-xl border px-3 py-2 transition-all duration-300 ${ROW_BG[status]}`}>
                  <button
                    type="button"
                    onClick={() => toggleExpand(row.key + idx)}
                    className="flex w-full items-center gap-3 text-left"
                    aria-expanded={isOpen}
                  >
                    <span className="text-foreground/80 transition-transform duration-200" style={{ transform: isOpen ? 'rotate(90deg)' : 'rotate(0deg)' }}>▶</span>
                    <span className="text-muted-foreground">{shortTime(head.timestamp)}</span>
                    <span className="text-foreground">{formatUserHandle(head.user_id)}</span>
                    <span className="text-foreground/90">{head.feature_vector?.action_type}</span>
                    <span className="text-muted-foreground">@{head.feature_vector?.location_ip}</span>
                    <span className="ml-auto font-semibold text-muted-foreground">
                      {row.events.length} similar events
                    </span>
                    <span className="text-foreground/80">trust {Math.round(head.trust_score ?? 0)}</span>
                    <span className={`rounded-md px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.2em] ${status === 'Normal' ? '' : 'bg-foreground/5'} ${STATUS_COLOR[status]}`}>{status}</span>
                  </button>
                  <div
                    className="overflow-hidden transition-[max-height,opacity] duration-300 ease-out"
                    style={{ maxHeight: isOpen ? `${row.events.length * 30 + 16}px` : '0px', opacity: isOpen ? 1 : 0 }}
                  >
                    <div className="mt-2 space-y-1 border-t border-border/40 pt-2">
                      {row.events.map((evt) => (
                        <button
                          key={evt.event_id}
                          type="button"
                          onClick={() => setDetailEvent(evt)}
                          className="flex w-full items-center gap-3 rounded-md px-2 py-1 text-left text-[11px] hover:bg-card/60"
                        >
                          <span className="text-muted-foreground">{shortTime(evt.timestamp)}</span>
                          <span className="text-foreground/85">{evt.feature_vector?.action_type}</span>
                          <span className="text-muted-foreground">@{evt.feature_vector?.location_ip}</span>
                          <span className="ml-auto text-muted-foreground">trust {Math.round(evt.trust_score ?? 0)}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                </div>
              );
            }
            const evt = row.event;
            const status = evt.status ?? 'Normal';
            const flash = flashId === evt.event_id;
            return (
              <button
                key={evt.event_id}
                type="button"
                onClick={() => setDetailEvent(evt)}
                className={`flex w-full items-start gap-3 rounded-xl border px-3 py-2 text-left transition-all duration-300 hover:border-foreground/40 ${ROW_BG[status]} ${flash ? 'animate-[pulse_0.6s_ease-out]' : ''}`}
              >
                <span className="text-muted-foreground">{shortTime(evt.timestamp)}</span>
                <span className="text-foreground">{formatUserHandle(evt.user_id)}</span>
                <span className="text-foreground/90">{evt.feature_vector?.action_type}</span>
                <span className="text-muted-foreground">@{evt.feature_vector?.location_ip}</span>
                <span className={`ml-auto font-semibold ${STATUS_COLOR[status]}`}>
                  {status === 'CRITICAL THREAT' ? '!! ' : ''}
                  trust {Math.round(evt.trust_score ?? 0)}
                </span>
                <span className={`rounded-md px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.2em] ${status === 'Normal' ? '' : 'bg-foreground/5'} ${STATUS_COLOR[status]}`}>{status}</span>
              </button>
            );
          })}
        </div>
        {hasCritical && (
          <div className="mt-3 rounded-xl border border-border/70 bg-card/50 px-3 py-2 text-foreground/90">
            <span className="font-semibold">!! Malicious intent detected.</span> Recent events show off-hours access, sensitive resource downloads, or unrecognized IPs.
          </div>
        )}
      </div>

      {detailEvent && <EventDetailDrawer event={detailEvent} onClose={() => setDetailEvent(null)} />}
    </section>
  );
}

function Legend({ color, label }) {
  return (
    <span className="flex items-center gap-1.5">
      <span className={`h-2 w-2 rounded-full ${color}`} />
      {label}
    </span>
  );
}

function shortTime(ts) {
  if (!ts) return '--:--:--';
  try {
    return new Date(ts).toLocaleTimeString();
  } catch {
    return ts;
  }
}

function fmtTimestamp(ts) {
  if (!ts) return '—';
  try {
    return new Date(ts).toLocaleString();
  } catch {
    return ts;
  }
}

function EventDetailDrawer({ event, onClose }) {
  const fv = event.feature_vector ?? {};
  const meta = event.metadata ?? {};
  const rules = event.rules ?? [];
  const reasons = event.reasons ?? [];
  const status = event.status ?? 'Normal';
  const isCritical = status === 'CRITICAL THREAT';
  const safeDevApplied = Boolean(meta.is_safe_dev || meta.baseline_match);
  const correlation = event.attack_chain || meta.attack_chain;
  const recommendation = event.suggested_mitigation || rules?.[0]?.mitigation || 'Continue monitoring; no immediate action required.';

  // Reasoning the rule engine produced for *why NOT*: any rules that fired
  // but were dampened by safe-dev or dedup, otherwise infer from absence.
  const dampened = rules.filter((r) => r.dedup || r.enterprise_damped);
  const whyNotFlagged = isCritical
    ? null
    : safeDevApplied
      ? 'Safe-dev heuristics applied — action matches the developer baseline for this endpoint.'
      : dampened.length
        ? `Rule cooldown / enterprise damping reduced ${dampened.length} repeat finding(s).`
        : 'No high-severity rule matched; signals stayed within baseline tolerance.';

  return (
    <div className="fixed inset-0 z-50 flex items-stretch justify-end bg-background/80 backdrop-blur-sm" onClick={onClose}>
      <aside
        className="flex h-full w-full max-w-md flex-col border-l border-border/60 bg-background text-foreground shadow-2xl"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="Event detail"
      >
        <header className="flex items-start justify-between gap-3 border-b border-border/60 px-5 py-4">
          <div className="min-w-0">
            <p className="text-[10px] uppercase tracking-[0.3em] text-muted-foreground">Event Detail</p>
            <h3 className="mt-1 truncate font-display text-lg text-foreground">{event.event_type || fv.action_type || 'event'}</h3>
            <p className="text-[11px] text-muted-foreground">{fmtTimestamp(event.timestamp)}</p>
          </div>
          <button onClick={onClose} className="rounded-full border border-border/60 bg-card/50 px-3 py-1 text-xs text-muted-foreground hover:bg-card/70 hover:text-foreground">Close</button>
        </header>
        <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4 text-sm">
          {meta.target_user && (
            <div className="rounded-lg border border-primary/40 bg-primary/10 px-3 py-2">
              <p className="text-[10px] uppercase tracking-[0.28em] text-primary">
                Target Account · {meta.target_user_op === 'delete' ? 'Deleted' : 'Created'}
              </p>
              <p className="mt-1 font-display text-lg text-foreground">{meta.target_user}</p>
              <p className="mt-0.5 text-[11px] text-muted-foreground">
                {event.user_id || event.username || 'actor'} {meta.target_user_op === 'delete' ? 'removed' : 'created'} this account.
              </p>
            </div>
          )}
          <Section title="Identity & Source">
            <DetailRow label="Hostname" value={event.hostname ?? meta.hostname ?? '—'} />
            <DetailRow label="IP" value={fv.location_ip ?? '—'} />
            <DetailRow label="Actor" value={event.username ?? event.user_id ?? '—'} />
            {meta.target_user && <DetailRow label="Target Account" value={meta.target_user} accent="warn" />}
            <DetailRow label="Telemetry Source" value={event.source ?? meta.telemetry_source ?? 'simulation'} />
            <DetailRow label="System Mode" value={event.system_mode ?? meta.system_mode ?? '—'} />
          </Section>

          <Section title="Classification">
            <DetailRow label="Severity" value={event.severity ?? '—'} />
            <DetailRow label="Status" value={status} accent={isCritical ? 'critical' : status === 'Suspicious' ? 'warn' : 'ok'} />
            <DetailRow label="Trust Score" value={(event.trust_score ?? 0).toFixed?.(1) ?? event.trust_score ?? '—'} />
            <DetailRow label="Trust Impact" value={event.trust_impact != null ? event.trust_impact.toFixed?.(2) ?? event.trust_impact : '—'} />
            <DetailRow label="Previous Trust" value={event.previous_trust != null ? event.previous_trust.toFixed?.(1) ?? event.previous_trust : '—'} />
            <DetailRow label="Confidence" value={event.confidence != null ? `${event.confidence}%` : '—'} />
            <DetailRow label="Impacted Area" value={event.impacted_system_area ?? '—'} />
          </Section>

          <Section title="Why Flagged">
            {reasons.length === 0 && <p className="text-muted-foreground">No rule fired on this event.</p>}
            {reasons.map((r) => (
              <p key={r} className="text-foreground/90">• {r}</p>
            ))}
          </Section>

          {whyNotFlagged && (
            <Section title="Why Not Escalated">
              <p className="text-muted-foreground">{whyNotFlagged}</p>
            </Section>
          )}

          {rules.length > 0 && (
            <Section title="Rule Matches">
              {rules.map((rule, i) => (
                <div key={`${rule.rule}-${i}`} className="rounded-xl border border-border/60 bg-card/40 p-3">
                  <p className="font-display text-sm text-foreground">{rule.rule}</p>
                  <p className="mt-1 text-xs text-muted-foreground">{rule.why}</p>
                  <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-muted-foreground">
                    <span>severity: {rule.severity}</span>
                    <span>impact: {rule.trust_impact}</span>
                    {rule.dedup && <span className="text-amber-300">dedup-damped</span>}
                    {rule.enterprise_damped && <span className="text-amber-300">enterprise-damped</span>}
                  </div>
                  {rule.mitigation && <p className="mt-2 text-xs text-foreground/85">Mitigation: {rule.mitigation}</p>}
                </div>
              ))}
            </Section>
          )}

          <Section title="Process / Command">
            <DetailRow label="Process" value={meta.process_image ?? meta.parent_name ?? '—'} />
            <DetailRow label="Command Line" value={meta.cmdline ?? meta.command ?? '—'} />
            <DetailRow label="Directory" value={meta.directory ?? '—'} />
            <DetailRow label="Process User" value={meta.raw_process_username ?? meta.process_username ?? '—'} />
          </Section>

          <Section title="Heuristics">
            <DetailRow label="Safe-Dev Applied" value={safeDevApplied ? 'Yes' : 'No'} accent={safeDevApplied ? 'ok' : undefined} />
            <DetailRow label="Baseline Match" value={meta.baseline_match ? 'Yes' : 'No'} />
            <DetailRow label="Repeat Label" value={event.repeat_label ?? meta.repeat_label ?? '—'} />
          </Section>

          {correlation && (
            <Section title="Correlation Chain">
              <p className="font-display text-sm text-foreground">{correlation.name}</p>
              <p className="mt-1 text-xs text-muted-foreground">{correlation.explanation ?? 'Linked attack pattern detected.'}</p>
              {Array.isArray(correlation.steps) && (
                <ul className="mt-2 list-disc space-y-0.5 pl-5 text-xs text-foreground/85">
                  {correlation.steps.map((s, i) => <li key={i}>{s.rule || s.why || JSON.stringify(s)}</li>)}
                </ul>
              )}
            </Section>
          )}

          <Section title="Recommended Action">
            <p className="text-foreground/95">{recommendation}</p>
          </Section>
        </div>
      </aside>
    </div>
  );
}

function Section({ title, children }) {
  return (
    <section>
      <p className="mb-2 text-[10px] uppercase tracking-[0.3em] text-muted-foreground">{title}</p>
      <div className="space-y-1.5">{children}</div>
    </section>
  );
}

function DetailRow({ label, value, accent }) {
  const accentClass = accent === 'critical' ? 'text-rose-300' : accent === 'warn' ? 'text-amber-300' : accent === 'ok' ? 'text-emerald-300' : 'text-foreground';
  return (
    <div className="flex items-baseline justify-between gap-3 text-xs">
      <span className="text-muted-foreground">{label}</span>
      <span className={`text-right ${accentClass}`}>{value === '' || value == null ? '—' : String(value)}</span>
    </div>
  );
}
