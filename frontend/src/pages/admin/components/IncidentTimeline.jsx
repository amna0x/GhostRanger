import { useEffect, useMemo, useState } from 'react';
import { api } from '../../../api/client.js';
import { Activity, ChevronRight } from '../../../components/icons.jsx';

const SEV_TONES = {
  critical: 'border-destructive/40 bg-destructive/10 text-destructive dark:text-rose-100',
  high: 'border-orange-500/40 bg-orange-500/10 text-orange-700 dark:text-orange-100',
  medium: 'border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-100',
  low: 'border-cyan-500/40 bg-cyan-500/10 text-cyan-700 dark:text-cyan-100',
  informational: 'border-border/60 bg-card/50 text-foreground',
};

export function IncidentTimeline({ onSelect }) {
  const [incidents, setIncidents] = useState([]);
  const [error, setError] = useState(null);

  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const payload = await api.listIncidents();
        if (alive) {
          setIncidents(payload.incidents || []);
          setError(null);
        }
      } catch (e) {
        if (alive) setError(e.message);
      }
    };
    tick();
    const id = setInterval(tick, 3500);
    return () => { alive = false; clearInterval(id); };
  }, []);

  if (error) {
    return (
      <div className="rounded-xl border border-destructive/30 bg-destructive/10 p-3 text-sm text-destructive dark:text-rose-100">
        Incident feed error: {error}
      </div>
    );
  }
  if (incidents.length === 0) {
    return (
      <div className="rounded-xl border border-border/60 bg-card/40 p-4 text-sm text-muted-foreground">
        No active incidents.
      </div>
    );
  }

  return (
    <div className="grid gap-3">
      {incidents.map((inc) => (
        <IncidentCard key={inc.incident_id} incident={inc} onSelect={onSelect} />
      ))}
    </div>
  );
}

function IncidentCard({ incident, onSelect }) {
  const [expanded, setExpanded] = useState(false);
  const tone = SEV_TONES[incident.severity] || SEV_TONES.informational;
  const timeline = useMemo(() => incident.timeline || [], [incident.timeline]);
  return (
    <div className={`rounded-2xl border p-4 transition ${tone}`}>
      <div className="flex items-start gap-3">
        <Activity className="h-4 w-4 mt-1" />
        <div className="min-w-0 flex-1">
          <button type="button" onClick={() => setExpanded((v) => !v)} className="block w-full text-left">
            <div className="flex items-center gap-2">
              <p className="font-display text-base text-foreground">{incident.title}</p>
              {incident.closed && <span className="rounded-full border border-slate-500/40 px-2 py-0.5 text-[10px] uppercase tracking-[0.18em] text-foreground/85">closed</span>}
              <ChevronRight className={`ml-auto h-4 w-4 transition ${expanded ? 'rotate-90' : ''}`} />
            </div>
            <p className="mt-1 text-xs text-foreground/85">{incident.summary}</p>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-[10px] uppercase tracking-[0.2em] text-muted-foreground">
              <span>endpoint: {incident.affected_endpoint || incident.hostname || '—'}</span>
              <span>·</span>
              <span>severity: {incident.severity}</span>
              <span>·</span>
              <span>events: {incident.event_count}</span>
              {incident.mitre_tags?.length > 0 && (
                <>
                  <span>·</span>
                  <span>MITRE: {incident.mitre_tags.join(', ')}</span>
                </>
              )}
            </div>
          </button>
          {expanded && (
            <div className="mt-3 grid gap-3 border-t border-border/60 pt-3">
              {incident.recommended_actions?.length > 0 && (
                <div>
                  <p className="text-[10px] uppercase tracking-[0.22em] text-muted-foreground">Recommended actions</p>
                  <ul className="mt-1 list-disc pl-5 text-[11px] text-foreground">
                    {incident.recommended_actions.map((a, i) => (
                      <li key={i}>{a}</li>
                    ))}
                  </ul>
                </div>
              )}
              {timeline.length > 0 && (
                <div>
                  <p className="text-[10px] uppercase tracking-[0.22em] text-muted-foreground">Attack chain</p>
                  <ol className="relative mt-2 grid gap-2 border-l border-border/60 pl-3">
                    {timeline.map((e, i) => (
                      <li key={i} className="text-[11px] text-foreground">
                        <span className="rounded-full bg-card/60 px-2 py-0.5 text-[10px] uppercase tracking-[0.18em] text-muted-foreground">
                          {String(e.timestamp || '').slice(11, 19)}
                        </span>
                        <span className="ml-2 font-medium text-foreground">{e.action || '—'}</span>
                        <span className="ml-2 text-[10px] uppercase tracking-[0.18em] text-muted-foreground">{e.severity || '—'}</span>
                        {e.command && (
                          <pre className="mt-1 overflow-x-auto rounded-md border border-border/60 bg-background/70 p-2 text-[10px] text-foreground">{e.command}</pre>
                        )}
                      </li>
                    ))}
                  </ol>
                </div>
              )}
              <div className="flex justify-end">
                <button
                  type="button"
                  onClick={() => onSelect?.(incident)}
                  className="rounded-lg border border-cyan-500/40 bg-cyan-500/10 px-3 py-1 text-[11px] uppercase tracking-[0.2em] text-cyan-700 hover:border-cyan-500/60 dark:text-cyan-100 dark:border-cyan-300/40 dark:bg-cyan-300/[0.06] dark:hover:border-cyan-300/60"
                >
                  Investigate endpoint
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
