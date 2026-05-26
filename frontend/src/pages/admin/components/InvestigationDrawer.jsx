import { useEffect, useMemo, useState } from 'react';
import { Activity, Alert, Cpu, Network, Pulse, Radar, Terminal, X } from '../../../components/icons.jsx';
import { TONE_BADGE } from '../../../lib/theme.js';
import { ProcTree } from './ProcTree.jsx';
import { TrustHistoryGraph } from './TrustHistoryGraph.jsx';
import { api } from '../../../api/client.js';

export function InvestigationDrawer({ open, target, snapshot, onClose }) {
  const [adminBusy, setAdminBusy] = useState(false);
  const [adminToast, setAdminToast] = useState(null);
  const [accountDisabled, setAccountDisabled] = useState(false);

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  useEffect(() => {
    if (!open) {
      setAdminToast(null);
      setAccountDisabled(false);
    }
  }, [open, target?.user_id]);

  const userId = target?.user_id;

  // Resolve the persisted disabled state from the endpoint registry so the
  // Quarantined chip survives a navigation away. `local` state alone would
  // flip back to "Disable Account" because it resets on drawer reopen.
  const refreshDisabledState = async (uid) => {
    if (!uid) return;
    try {
      const data = await api.listEndpoints();
      const match = (data?.endpoints || []).find(
        (ep) => (ep?.username || '').toLowerCase() === uid.toLowerCase(),
      );
      const tags = match?.tags || [];
      setAccountDisabled(tags.includes('disabled'));
    } catch {
      /* keep last known state */
    }
  };

  useEffect(() => {
    if (!open || !userId) return undefined;
    refreshDisabledState(userId);
    const id = setInterval(() => refreshDisabledState(userId), 4000);
    return () => clearInterval(id);
  }, [open, userId]);

  const handleDisable = async () => {
    if (!userId || adminBusy) return;
    setAdminBusy(true);
    try {
      await api.adminDisableUser(userId);
      setAccountDisabled(true);
      setAdminToast({ ok: true, text: `${userId} disabled — account locked` });
      refreshDisabledState(userId);
    } catch (err) {
      setAdminToast({ ok: false, text: err?.payload?.detail || err.message || 'disable failed' });
    } finally {
      setAdminBusy(false);
    }
  };
  const handleEnable = async () => {
    if (!userId || adminBusy) return;
    setAdminBusy(true);
    try {
      await api.adminEnableUser(userId);
      setAccountDisabled(false);
      setAdminToast({ ok: true, text: `${userId} re-enabled` });
      refreshDisabledState(userId);
    } catch (err) {
      setAdminToast({ ok: false, text: err?.payload?.detail || err.message || 'enable failed' });
    } finally {
      setAdminBusy(false);
    }
  };
  const PROTECTED = ['amnak', 'khan', 'aimen', 'administrator'];
  const isProtected = PROTECTED.includes((userId || '').toLowerCase());

  const handleDelete = async () => {
    if (!userId || adminBusy || isProtected) return;
    if (!window.confirm(`Permanently delete account "${userId}"? This cannot be undone.`)) return;
    setAdminBusy(true);
    try {
      await api.adminDeleteUser(userId);
      setAdminToast({ ok: true, text: `${userId} deleted` });
      refreshDisabledState(userId);
    } catch (err) {
      setAdminToast({ ok: false, text: err?.payload?.detail || err.message || 'delete failed' });
    } finally {
      setAdminBusy(false);
    }
  };
  const focusUser = useMemo(() => {
    if (!userId) return null;
    return (snapshot?.users || []).find((u) => u.user_id === userId) || target;
  }, [userId, snapshot?.users, target]);

  const userEvents = useMemo(() => {
    if (!userId) return [];
    return (snapshot?.activity || []).filter((e) => e.user_id === userId);
  }, [userId, snapshot?.activity]);

  const userAlerts = useMemo(() => {
    if (!userId) return [];
    return (snapshot?.alerts || []).filter((a) => a.user_id === userId);
  }, [userId, snapshot?.alerts]);

  const trustHistory = useMemo(() => {
    if (!userId) return [];
    if (snapshot?.trust?.focus_user === userId) return snapshot.trust.history || [];
    // Fallback: derive from this user's recent events
    return userEvents.slice().reverse().map((e) => ({ trust_score: e.trust_score, timestamp: e.timestamp }));
  }, [userId, snapshot?.trust, userEvents]);

  const ports = (snapshot?.telemetry?.tracked_ports_list)
    || (snapshot?.firewall_events || [])
        .filter((e) => e.metadata?.port)
        .map((e) => ({ port: e.metadata.port, ts: e.timestamp, action: e.feature_vector?.action_type }));

  if (!open || !target) return null;

  return (
    <>
      <div className="fixed inset-0 z-30 bg-background/80 backdrop-blur-[2px]" onClick={onClose} />
      <aside className="fixed right-0 top-0 z-40 flex h-full w-full max-w-[760px] flex-col border-l border-border/60 bg-background shadow-[0_0_60px_rgba(0,0,0,0.4)] animate-[drawerIn_240ms_ease]">
        <header className="flex flex-col gap-3 border-b border-border/60 px-5 py-4">
          <div className="flex items-start justify-between gap-4">
            <div className="min-w-0">
              <p className="text-[10px] uppercase tracking-[0.32em] text-destructive/80 dark:text-rose-200/80">Investigation</p>
              <h2 className="mt-1 truncate font-display text-2xl text-foreground">{focusUser?.user_id || target.user_id}</h2>
              <p className="mt-1 text-xs text-muted-foreground">
                {(snapshot?.telemetry?.hostname || target.hostname || 'endpoint')}
                {' · '}
                <span className="text-muted-foreground">{snapshot?.telemetry?.device_id || target.device_id || ''}</span>
              </p>
            </div>
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-border/60 p-2 text-muted-foreground hover:border-destructive/40 hover:text-destructive dark:hover:text-rose-100"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {!accountDisabled ? (
              <button
                type="button"
                onClick={handleDisable}
                disabled={adminBusy || !userId || isProtected}
                className="inline-flex items-center gap-2 rounded-md border border-destructive/50 bg-destructive/15 px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-destructive transition hover:bg-destructive/25 disabled:opacity-50"
                title={isProtected ? `${userId} is protected — cannot be disabled` : `net user ${userId} /active:no (shows "account has been disabled — see administrator")`}
              >
                {adminBusy ? 'Working…' : 'Disable Account'}
              </button>
            ) : (
              <button
                type="button"
                onClick={handleEnable}
                disabled={adminBusy || !userId}
                className="inline-flex items-center gap-2 rounded-md border border-emerald-500/50 bg-emerald-500/15 px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-emerald-700 dark:text-emerald-200 transition hover:bg-emerald-500/25 disabled:opacity-50"
                title={`net user ${userId} /active:yes`}
              >
                {adminBusy ? 'Working…' : 'Re-enable Account'}
              </button>
            )}
            {!isProtected && (
              <button
                type="button"
                onClick={handleDelete}
                disabled={adminBusy || !userId}
                className="inline-flex items-center gap-2 rounded-md border border-destructive/60 bg-destructive/20 px-3 py-1.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-destructive transition hover:bg-destructive/30 disabled:opacity-50"
                title={`net user ${userId} /delete — permanent, irreversible`}
              >
                {adminBusy ? 'Working…' : 'Delete Account'}
              </button>
            )}
            {isProtected && (
              <span className="inline-flex items-center gap-1 rounded-md border border-emerald-500/40 bg-emerald-500/10 px-2 py-1 text-[10px] uppercase tracking-[0.18em] text-emerald-700 dark:text-emerald-200">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                Protected
              </span>
            )}
            {accountDisabled && (
              <span className="inline-flex items-center gap-1 rounded-md border border-destructive/40 bg-destructive/10 px-2 py-1 text-[10px] uppercase tracking-[0.18em] text-destructive">
                <span className="h-1.5 w-1.5 rounded-full bg-destructive" />
                Quarantined
              </span>
            )}
            {adminToast && (
              <span
                className={`truncate rounded-md border px-2 py-1 text-[11px] ${
                  adminToast.ok
                    ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-200'
                    : 'border-destructive/40 bg-destructive/10 text-destructive'
                }`}
              >
                {adminToast.text}
              </span>
            )}
          </div>
        </header>

        <div className="flex-1 overflow-y-auto px-5 py-4">
          <section className="grid gap-3 md:grid-cols-3">
            <Stat tone={tone(focusUser?.last_status)} label="Status" value={focusUser?.last_status || 'Awaiting'} icon={<Pulse />} />
            <Stat tone="info" label="Trust" value={Math.round(focusUser?.current_trust ?? 100)} icon={<Activity />} />
            <Stat tone="info" label="Events" value={focusUser?.events ?? userEvents.length} icon={<Radar />} />
          </section>

          <Section title="Trust History" icon={<Activity className="h-4 w-4" />}>
            <TrustHistoryGraph history={trustHistory} />
          </Section>

          <Section title="Active Alerts" icon={<Alert className="h-4 w-4" />}>
            {userAlerts.length === 0 && <Empty text="No alerts for this principal." />}
            <div className="space-y-2">
              {userAlerts.slice(0, 8).map((a) => (
                <article key={a.event_id} className="rounded-lg border border-destructive/40 bg-destructive/10 p-2">
                  <div className="flex items-center justify-between gap-3 text-xs">
                    <span className="font-mono text-destructive dark:text-rose-200">{a.feature_vector?.action_type}</span>
                    <span className="text-[10px] uppercase tracking-[0.2em] text-destructive dark:text-rose-300">{a.status}</span>
                  </div>
                  <p className="mt-1 text-sm text-foreground">{(a.reasons || [])[0] || 'Critical rule fired.'}</p>
                </article>
              ))}
            </div>
          </Section>

          <Section title="Live Process Timeline" icon={<Terminal className="h-4 w-4" />}>
            {userEvents.length === 0 && <Empty text="No events for this principal yet." />}
            <ol className="relative ml-2 border-l border-border/60 pl-4">
              {userEvents.slice(0, 25).map((e) => (
                <li key={e.event_id} className="relative mb-3">
                  <span className={`absolute -left-[19px] top-1 h-2 w-2 rounded-full ${dot(e.status)}`} />
                  <div className="flex items-center justify-between gap-3 text-xs">
                    <span className="font-mono text-foreground/85">{new Date(e.timestamp).toLocaleTimeString()}</span>
                    <span className={`text-[10px] uppercase tracking-[0.18em] ${pillText(e.status)}`}>{e.status}</span>
                  </div>
                  <p className="mt-1 text-sm text-foreground">
                    {e.feature_vector?.action_type}
                    {e.metadata?.parent_name && (
                      <span className="ml-2 text-[11px] text-muted-foreground">via {e.metadata.parent_name}</span>
                    )}
                  </p>
                  {(e.metadata?.command || e.metadata?.cmdline) && (
                    <pre className="mt-1 overflow-x-auto rounded-md bg-background/80 p-2 font-mono text-[11px] leading-relaxed text-primary">{e.metadata.cmdline || e.metadata.command}</pre>
                  )}
                  {(e.reasons || []).length > 0 && (
                    <p className="mt-1 text-[11px] text-muted-foreground">{(e.reasons || [])[0]}</p>
                  )}
                </li>
              ))}
            </ol>
          </Section>

          <Section title="Process Ancestry" icon={<Cpu className="h-4 w-4" />}>
            <ProcTree events={userEvents.slice(0, 30)} />
          </Section>

          <Section title="Open Ports / Exposure" icon={<Network className="h-4 w-4" />}>
            {(!ports || ports.length === 0) && <Empty text="No port activity captured." />}
            <div className="grid gap-1 md:grid-cols-3">
              {(ports || []).slice(0, 18).map((p, i) => (
                <div key={`${p.port}-${i}`} className="rounded-md border border-border/60 bg-card/40 px-3 py-2 text-xs">
                  <span className="font-mono text-primary">:{p.port}</span>
                  <span className="ml-2 text-muted-foreground">{p.action || 'listening'}</span>
                </div>
              ))}
            </div>
          </Section>

          <Section title="Telemetry Metadata" icon={<Pulse className="h-4 w-4" />}>
            <div className="grid gap-2 text-xs md:grid-cols-2">
              <Meta label="Hostname" value={snapshot?.telemetry?.hostname} />
              <Meta label="Device" value={snapshot?.telemetry?.device_id} />
              <Meta label="Username" value={snapshot?.telemetry?.username} />
              <Meta label="Monitor Root" value={snapshot?.telemetry?.monitor_root} />
              <Meta label="Tracked Files" value={snapshot?.telemetry?.tracked_files} />
              <Meta label="Tracked Ports" value={snapshot?.telemetry?.tracked_ports} />
              <Meta label="EventLog" value={snapshot?.telemetry?.eventlog?.enabled ? 'enabled' : 'inactive'} />
              <Meta label="Platform" value={snapshot?.telemetry?.eventlog?.platform} />
            </div>
          </Section>
        </div>
      </aside>
      <style>{`@keyframes drawerIn{from{transform:translateX(40px);opacity:0}to{transform:translateX(0);opacity:1}}`}</style>
    </>
  );
}

function Section({ title, icon, children }) {
  return (
    <section className="mt-5">
      <div className="mb-2 flex items-center gap-2 text-[10px] uppercase tracking-[0.28em] text-muted-foreground">
        {icon}{title}
      </div>
      <div>{children}</div>
    </section>
  );
}

function Stat({ tone, label, value, icon }) {
  return (
    <div className={`rounded-lg border p-3 ${TONE_BADGE[tone] || TONE_BADGE.info}`}>
      <div className="flex items-center justify-between text-[10px] uppercase tracking-[0.22em]">
        {label}
        <span className="opacity-70">{icon}</span>
      </div>
      <p className="mt-1 font-display text-2xl text-foreground">{value}</p>
    </div>
  );
}

function Meta({ label, value }) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-md border border-border/60 bg-background/70 px-3 py-2">
      <span className="text-[10px] uppercase tracking-[0.18em] text-muted-foreground">{label}</span>
      <span className="truncate text-right text-foreground">{String(value ?? 'unknown')}</span>
    </div>
  );
}

function Empty({ text }) {
  return <div className="rounded-md border border-border/60 bg-card/40 px-3 py-3 text-xs text-muted-foreground">{text}</div>;
}

function tone(status) {
  if (status === 'CRITICAL THREAT' || status === 'Locked') return 'danger';
  if (status === 'Suspicious') return 'watch';
  return 'safe';
}
function dot(status) {
  if (status === 'CRITICAL THREAT') return 'bg-rose-400 shadow-[0_0_8px_rgba(244,63,94,0.7)]';
  if (status === 'Suspicious') return 'bg-amber-400 shadow-[0_0_8px_rgba(245,158,11,0.7)]';
  return 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.7)]';
}
function pillText(status) {
  if (status === 'CRITICAL THREAT') return 'text-destructive dark:text-rose-200';
  if (status === 'Suspicious') return 'text-amber-700 dark:text-amber-200';
  return 'text-emerald-700 dark:text-emerald-200';
}
