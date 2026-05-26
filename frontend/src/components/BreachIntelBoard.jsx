import { useEffect, useRef, useState } from 'react';
import { gsap } from 'gsap';
import { useGSAP } from '@gsap/react';
import { Grid } from './icons.jsx';

gsap.registerPlugin(useGSAP);

export function BreachIntelBoard({ board }) {
  const tiles = board?.tiles ?? [];
  const [openTile, setOpenTile] = useState(null);
  const [expanded, setExpanded] = useState(false);
  const contentRef = useRef(null);
  const tilesRef = useRef(null);

  useEffect(() => {
    const el = contentRef.current;
    if (!el) return;

    const targetHeight = expanded ? el.scrollHeight : Math.min(400, el.scrollHeight);
    const fromHeight = el.offsetHeight || targetHeight;

    gsap.killTweensOf(el);
    gsap.fromTo(
      el,
      { height: fromHeight, opacity: expanded ? 0.92 : 1 },
      {
        height: targetHeight,
        opacity: 1,
        duration: 0.42,
        ease: 'power3.out',
        onComplete: () => {
          gsap.set(el, { height: expanded ? 'auto' : `${targetHeight}px` });
        },
      },
    );
  }, [expanded, tiles.length]);

  useGSAP(
    () => {
      if (!expanded || !tilesRef.current) return;
      const tileNodes = tilesRef.current.querySelectorAll('[data-risk-tile]');
      if (!tileNodes.length) return;
      gsap.fromTo(
        tileNodes,
        { opacity: 0, y: 10, scale: 0.98 },
        {
          opacity: 1,
          y: 0,
          scale: 1,
          duration: 0.28,
          ease: 'power2.out',
          stagger: 0.03,
          clearProps: 'transform,opacity',
        },
      );
    },
    { dependencies: [expanded, tiles.length], scope: tilesRef },
  );

  return (
    <section className="panel">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div>
          <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">Breach Intelligence Panel</p>
          <h2 className="mt-2 font-display text-3xl text-foreground">Risk board</h2>
          <p className="mt-1 text-xs text-muted-foreground">Click any tile for severity, affected users, trust impact, and recommendations.</p>
        </div>
        <div className="flex flex-col items-end gap-2">
          <div className="flex items-center gap-2 rounded-full border border-border/60 bg-card/50 px-3 py-2 text-xs text-muted-foreground">
            <Grid className="h-4 w-4 text-foreground" />
            {board?.active_count ?? 0} active tiles
          </div>
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="rounded-full border border-border/60 bg-card/40 px-3 py-1 text-[10px] uppercase tracking-[0.2em] text-muted-foreground hover:text-foreground"
            aria-expanded={expanded}
          >
            {expanded ? 'Collapse board' : 'Expand board'}
          </button>
        </div>
      </div>

      <div
        ref={contentRef}
        className="overflow-hidden pr-2 pb-2"
        style={{ height: expanded ? 'auto' : '400px' }}
      >
        <div ref={tilesRef} className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {tiles.map((tile) => {
          const active = tile.active;
          return (
            <button
              data-risk-tile
              key={tile.category}
              type="button"
              onClick={() => setOpenTile(tile)}
              className={`text-left rounded-[1.2rem] border p-3 transition-all duration-300 hover:border-foreground/40 ${active
                ? 'border-border/80 bg-card/70 shadow-neon-strong'
                : 'border-border/60 bg-card/40'
                }`}
            >
              <div className="flex items-start justify-between gap-2">
                <p className="font-display text-sm leading-tight text-foreground break-words">{tile.category}</p>
                <span
                  className={`shrink-0 rounded-full px-2 py-0.5 text-[9px] uppercase tracking-[0.18em] ${active ? 'bg-foreground/10 text-foreground' : 'bg-card/60 text-muted-foreground'
                    }`}
                >
                  {active ? 'Hot' : 'Standby'}
                </span>
              </div>
              <p className="mt-2 text-xs leading-5 text-muted-foreground line-clamp-2">
                {tile.last_evidence?.reason ?? 'No linked anomaly yet. Monitoring remains passive.'}
              </p>
              <div className="mt-3 flex items-center justify-between gap-2 text-[11px] text-muted-foreground">
                <span className="truncate">{tile.hits} detections</span>
                <span className="truncate max-w-[55%] text-right">{tile.last_evidence?.user_id ?? 'No subject'}</span>
              </div>
            </button>
          );
        })}
        </div>
      </div>

      {openTile && <RiskTileDrawer tile={openTile} onClose={() => setOpenTile(null)} />}
    </section>
  );
}

function RiskTileDrawer({ tile, onClose }) {
  const recentEvents = tile.recent_events || tile.events || [];
  const affectedUsers = tile.affected_users || (tile.last_evidence?.user_id ? [tile.last_evidence.user_id] : []);
  const recommendation = tile.recommendation || tile.last_evidence?.mitigation || defaultRecommendation(tile.category);
  return (
    <div className="fixed inset-0 z-50 flex items-stretch justify-end bg-background/80 backdrop-blur-sm" onClick={onClose}>
      <aside
        className="flex h-full w-full max-w-md flex-col border-l border-border/60 bg-background text-foreground shadow-2xl"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label={`${tile.category} details`}
      >
        <header className="flex items-start justify-between gap-3 border-b border-border/60 px-5 py-4">
          <div className="min-w-0">
            <p className="text-[10px] uppercase tracking-[0.3em] text-muted-foreground">Risk Tile</p>
            <h3 className="mt-1 truncate font-display text-lg text-foreground">{tile.category}</h3>
            <p className="text-[11px] text-muted-foreground">{tile.active ? 'Hot — recent evidence' : 'Standby — no recent evidence'}</p>
          </div>
          <button onClick={onClose} className="rounded-full border border-border/60 bg-card/50 px-3 py-1 text-xs text-muted-foreground hover:bg-card/70 hover:text-foreground">Close</button>
        </header>
        <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4 text-sm">
          <Section title="Severity Reasoning">
            <p className="text-foreground/90">{tile.severity_reason || tile.last_evidence?.reason || 'Tile lights up when a detector rule matches an event in this category. No active reasoning while standby.'}</p>
          </Section>
          <Section title="Detections">
            <Row label="Total hits" value={tile.hits ?? 0} />
            <Row label="Last subject" value={tile.last_evidence?.user_id || '—'} />
            <Row label="Last trust impact" value={tile.last_evidence?.trust_impact ?? '—'} />
            <Row label="Last status" value={tile.last_evidence?.status || '—'} />
          </Section>
          {affectedUsers.length > 0 && (
            <Section title="Affected Users">
              <ul className="list-disc space-y-0.5 pl-5 text-foreground/90">
                {affectedUsers.slice(0, 12).map((u) => <li key={u}>{u}</li>)}
              </ul>
            </Section>
          )}
          {recentEvents.length > 0 && (
            <Section title="Recent Evidence">
              <ul className="space-y-1.5">
                {recentEvents.slice(0, 8).map((e, i) => (
                  <EvidenceItem key={e.event_id || i} evt={e} />
                ))}
              </ul>
            </Section>
          )}
          <Section title="Recommendation">
            <p className="text-foreground/95">{recommendation}</p>
          </Section>
        </div>
      </aside>
    </div>
  );
}

function defaultRecommendation(category) {
  const map = {
    'Credential Abuse': 'Rotate credentials for affected accounts and review recent sign-in IPs.',
    'Insider Threat': 'Open a behavior review ticket; correlate with HR/IAM status.',
    'Data Exfiltration': 'Lock down sensitive shares and compare with DLP/file-share logs.',
    'Behavioral Anomaly': 'Continue monitoring and surface the user to an analyst for context.',
    'Unusual Access Pattern': 'Verify VPN/geo policy; check whether the access was authorized.',
    'Privilege Misuse': 'Audit privileged-role assignments and revoke unexpected elevations.',
    'Firewall Tampering': 'Restore firewall profiles to baseline and confirm change-management approval.',
    'File Integrity Risk': 'Run integrity checks against approved baselines for the affected directory.',
  };
  return map[category] || 'Review the recent evidence and confirm whether the activity was authorized.';
}

function Section({ title, children }) {
  return (
    <section>
      <p className="mb-2 text-[10px] uppercase tracking-[0.3em] text-muted-foreground">{title}</p>
      <div className="space-y-1.5">{children}</div>
    </section>
  );
}

function Row({ label, value }) {
  return (
    <div className="flex items-baseline justify-between gap-3 text-xs">
      <span className="text-muted-foreground">{label}</span>
      <span className="text-right text-foreground">{value === '' || value == null ? '—' : String(value)}</span>
    </div>
  );
}

function EvidenceItem({ evt }) {
  const [open, setOpen] = useState(false);
  const detailEntries = Object.entries(evt).filter(
    ([k, v]) => !['event_id', 'timestamp', 'user_id', 'reason', 'why', 'action'].includes(k) && v != null && v !== '',
  );
  return (
    <li className="rounded-lg border border-border/60 bg-card/40 p-2 text-xs">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between gap-2 text-left"
        aria-expanded={open}
      >
        <span className="text-foreground/85">{evt.user_id || '—'}</span>
        <span className="flex items-center gap-2 text-muted-foreground">
          <span>{evt.timestamp ? new Date(evt.timestamp).toLocaleTimeString() : '—'}</span>
          <span className="text-foreground/70" style={{ transform: open ? 'rotate(90deg)' : 'rotate(0deg)', transition: 'transform 150ms ease' }}>▶</span>
        </span>
      </button>
      <p className="mt-1 text-muted-foreground">{evt.reason || evt.why || evt.action || '—'}</p>
      {open && detailEntries.length > 0 && (
        <dl className="mt-2 space-y-1 border-t border-border/40 pt-2">
          {detailEntries.slice(0, 12).map(([k, v]) => (
            <div key={k} className="flex items-baseline justify-between gap-3 text-[11px]">
              <dt className="text-muted-foreground">{k}</dt>
              <dd className="break-all text-right text-foreground/85">{typeof v === 'object' ? JSON.stringify(v) : String(v)}</dd>
            </div>
          ))}
        </dl>
      )}
    </li>
  );
}
