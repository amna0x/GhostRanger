import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../../api/client.js';
import { useDashboardStream } from '../../hooks/useDashboardStream.js';
import { Activity, Alert, Cpu, Ghost, Map as MapIcon, Pulse, Radar, Stack, TrendDown } from '../../components/icons.jsx';
import { TONE_BADGE } from '../../lib/theme.js';
import { useAuth } from '../../context/AuthContext.jsx';
import { BGPattern } from '@/components/ui/bg-pattern';
import { ThemeSwitch } from '@/components/ui/theme-switch-button';
import { AssistantAgent } from '../../components/AssistantAgent.jsx';
import { useHashView } from './components/SocSidebar.jsx';
import { Sidebar } from '@/components/ui/sidebar-with-submenu';
import {
  Gauge as GaugeIcon,
  LayoutDashboard,
  Radar as RadarIcon,
  Radio,
  Shield,
  Users as UsersIcon,
} from 'lucide-react';
import { useScrolled } from '../../hooks/useScrolled.js';
import { EventFilters, applyEventFilters } from './components/EventFilters.jsx';
import { InvestigationDrawer } from './components/InvestigationDrawer.jsx';
import { IncidentQueue } from './components/IncidentQueue.jsx';
import { HostTable } from './components/HostTable.jsx';
import { Heatmap } from './components/Heatmap.jsx';
import { EndpointGrid } from './components/EndpointGrid.jsx';
import { AlertQueueBySeverity } from './components/AlertQueueBySeverity.jsx';
import { IncidentTimeline } from './components/IncidentTimeline.jsx';
import { ErrorBoundary } from './components/ErrorBoundary.jsx';

const CRITICAL_SOUND_ACTIONS = new Set([
  'privilege_escalation',
  'firewall_disable',
  'command_exec',
  'file_delete',
  'service_creation',
  'scheduled_task',
  'persistence_attempt',
  'antivirus_disable',
  'encoded_command',
  'credential_dumping',
  'mass_deletion',
]);

const SOUND_COOLDOWN_MS = {
  critical: 20000,
  suspicious: 12000,
};

function isLogInputEvent(event) {
  return Boolean(
    event?.metadata?.log_input ||
    event?.metadata?.telemetry_source === 'log_input' ||
    event?.source === 'log_input' ||
    event?.system_mode === 'Enterprise Mode',
  );
}

export function AdminDashboard() {
  const { snapshot, wsState } = useDashboardStream({ pollFetch: () => api.getDashboard(), pollMs: 1800 });
  const [view, navigate] = useHashView('overview');
  const routerNavigate = useNavigate();
  const { session, signOut } = useAuth();
  const handleLogout = () => { signOut(); routerNavigate('/', { replace: true }); };
  const [drawerTarget, setDrawerTarget] = useState(null);
  const socNavItems = useMemo(() => [
    { id: 'overview', name: 'Mission Overview', icon: GaugeIcon },
    {
      id: 'fleet',
      name: 'Fleet',
      icon: UsersIcon,
      submenu: [
        { id: 'endpoints', name: 'Endpoints' },
        { id: 'hosts', name: 'Hosts' },
      ],
    },
    {
      id: 'threats',
      name: 'Threats',
      icon: RadarIcon,
      submenu: [
        { id: 'investigation', name: 'Investigation' },
        { id: 'alerts', name: 'Alert Queue' },
        { id: 'incidents', name: 'Incidents' },
        { id: 'heatmap', name: 'Heatmap' },
      ],
    },
    { id: 'telemetry', name: 'Telemetry Health', icon: Radio },
  ], []);
  const socFooter = useMemo(() => [
    { id: 'team', name: 'Team', icon: UsersIcon, href: '/team' },
    { id: 'go-dashboard', name: 'User Dashboard', icon: LayoutDashboard, href: '/dashboard' },
  ], []);
  const [filters, setFilters] = useState({ query: '', status: 'All', source: 'All', user: 'All', host: 'All' });
  const [toast, setToast] = useState(null);
  const [reportBusy, setReportBusy] = useState(false);
  const lastCriticalRef = useRef(null);
  const soundMemoryRef = useRef({ criticalAt: 0, suspiciousAt: 0, families: new Map() });
  const scrolled = useScrolled(24);
  const openUtilityTab = (href) => {
    const tab = window.open(href, '_blank', 'noopener,noreferrer');
    if (tab) tab.opener = null;
  };

  const downloadReport = async () => {
    setReportBusy(true);
    try {
      const blob = await api.getSessionReportDocx();
      const stamp = new Date().toISOString().replace(/[:.]/g, '-');
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `ghostranger-risk-assessment-${stamp}.docx`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      console.error('report download failed', err);
    } finally {
      setReportBusy(false);
    }
  };

  const activity = snapshot?.activity ?? [];
  const alerts = snapshot?.alerts ?? [];
  const users = snapshot?.users ?? [];
  const chains = snapshot?.attack_chains ?? [];
  const telemetry = snapshot?.telemetry;
  const systemMode = snapshot?.system_mode || 'Demo Mode';
  // Log-analysis mode = static upload review. SOC sounds + toast spam must
  // stay silent so the analyst can read events without alarms firing.
  const isLogAnalysisMode = systemMode === 'Enterprise Mode';
  const [dismissedAlerts, setDismissedAlerts] = useState(() => new Set());
  const dismissAlert = (id) => {
    if (!id) return;
    setDismissedAlerts((prev) => {
      const next = new Set(prev);
      next.add(id);
      return next;
    });
  };

  const filteredActivity = useMemo(() => applyEventFilters(activity, filters), [activity, filters]);
  const knownHosts = useMemo(
    () => Array.from(new Set(activity.map((e) => e.hostname).filter(Boolean))),
    [activity],
  );
  const knownUsers = useMemo(
    () => Array.from(new Set(activity.map((e) => e.user_id).filter(Boolean))),
    [activity],
  );

  const summary = useMemo(() => {
    const total = activity.length;
    const critical = activity.filter((e) => e.status === 'CRITICAL THREAT').length;
    const suspicious = activity.filter((e) => e.status === 'Suspicious').length;
    const normal = activity.filter((e) => e.status === 'Normal').length;
    return { total, critical, suspicious, normal };
  }, [activity]);

  useEffect(() => {
    // Log Analysis mode = static review. No sounds, no toasts.
    if (isLogAnalysisMode) return;
    const head = activity[0];
    if (isLogInputEvent(head)) return;
    if (!head || head.event_id === lastCriticalRef.current) return;
    const action = head.feature_vector?.action_type;
    const chainConfirmed = Boolean(head.attack_chain);
    const criticalSound = head.status === 'CRITICAL THREAT' && (CRITICAL_SOUND_ACTIONS.has(action) || chainConfirmed);
    const suspiciousSound = head.status === 'Suspicious';
    if (!criticalSound && !suspiciousSound) return;
    const level = criticalSound ? 'critical' : 'suspicious';
    const family = `${head.user_id || 'unknown'}:${action || 'event'}:${head.metadata?.classifier_tag || head.severity || head.status}`;
    if (!canPlaySound(soundMemoryRef.current, level, family)) return;
    lastCriticalRef.current = head.event_id;
    const targetUser = head.metadata?.target_user;
    const targetOp = head.metadata?.target_user_op;
    const reasonBase = (head.reasons || [])[0] || (criticalSound ? 'Critical incident' : 'Suspicious activity');
    const reason = targetUser
      ? `${head.user_id} ${targetOp === 'delete' ? 'deleted' : 'added'} account "${targetUser}"`
      : reasonBase;
    setToast({ id: head.event_id, action, user: head.user_id, level, reason, target: targetUser });
    playAlertTone(level);
    const t = setTimeout(() => setToast(null), 4500);
    return () => clearTimeout(t);
  }, [activity, isLogAnalysisMode]);

  const openDrawerForEvent = (evt) => {
    if (!evt) return;
    setDrawerTarget({
      user_id: evt.user_id,
      hostname: evt.hostname,
      device_id: evt.device_id,
    });
  };
  const openDrawerForUser = (u) => {
    if (!u?.user_id) return;
    setDrawerTarget({
      user_id: u.user_id,
      hostname: telemetry?.hostname,
      device_id: telemetry?.device_id,
    });
  };

  return (
    <div className="relative isolate flex min-h-screen flex-col bg-background text-foreground lg:flex-row">
      <BGPattern
        variant="grid"
        mask="fade-edges"
        size={72}
        fill="hsl(var(--foreground) / 0.12)"
        className="opacity-[0.7]"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 z-0 bg-[radial-gradient(circle_at_top,hsl(var(--foreground)/0.07),transparent_55%)]"
      />
      <Sidebar
        items={socNavItems}
        footer={socFooter}
        active={view}
        onSelect={(id, item) => {
          if (item?.href === '/dashboard') {
            openUtilityTab('/dashboard');
            return;
          }
          if (item?.href === '/team') {
            openUtilityTab('/team');
            return;
          }
          navigate(id);
        }}
        profile={{ name: session?.displayName || 'analyst', role: 'SOC Operator', email: session?.email }}
        brand={{ title: 'GhostRanger', subtitle: 'SOC Operations', icon: Shield }}
        statusLines={[
          { label: 'WebSocket', value: wsState || 'idle', tone: wsState === 'open' ? 'safe' : 'watch' },
          { label: 'Simulation', value: snapshot?.simulation?.phase || 'Idle', tone: snapshot?.simulation?.phase ? 'info' : 'safe' },
        ]}
        initialExpandedIds={['threats', 'fleet']}
        onLogout={handleLogout}
      />

      <div className="@container relative z-10 flex min-w-0 flex-1 flex-col">
        <header
          className={`sticky top-0 z-40 border-b border-border/60 bg-background/85 backdrop-blur-xl transition-[box-shadow,background-color] duration-300 ease-out ${scrolled ? 'shadow-[0_8px_24px_-12px_hsl(220_20%_2%/0.6)] bg-background/92' : ''}`}
        >
          <div className={`flex flex-wrap items-center gap-3 px-5 transition-[padding] duration-300 ease-out ${scrolled ? 'py-2' : 'py-4'}`}>
            <div>
              <p className={`uppercase tracking-[0.32em] text-muted-foreground transition-[font-size,opacity] duration-300 ease-out ${scrolled ? 'text-[9px] opacity-70' : 'text-[10px]'}`}>Security Operations Center</p>
              <h1 className={`font-display text-foreground transition-[font-size] duration-300 ease-out ${scrolled ? 'text-base' : 'text-2xl'}`}>{viewTitle(view)}</h1>
            </div>
            <div className="ml-auto flex flex-wrap items-center gap-2 text-xs">
              <StatusPill tone={wsState === 'open' ? 'safe' : 'watch'} icon={<Pulse className="h-3.5 w-3.5" />}>
                WS {wsState}
              </StatusPill>
              <StatusPill tone={snapshot?.simulation?.running ? 'safe' : 'watch'} icon={<Radar className="h-3.5 w-3.5" />}>
                {snapshot?.simulation?.phase || 'Idle'}
              </StatusPill>
              <StatusPill tone={telemetry?.eventlog?.ready ? 'safe' : telemetry?.eventlog?.enabled ? 'watch' : 'danger'} icon={<Cpu className="h-3.5 w-3.5" />}>
                EventLog {telemetry?.eventlog?.ready ? 'ready' : telemetry?.eventlog?.enabled ? 'audit off' : 'inactive'}
              </StatusPill>
              {session?.displayName && (
                <span className="hidden items-center rounded-full border border-border/60 bg-card/70 px-3 py-2 text-muted-foreground md:inline-flex">
                  {session.displayName}
                </span>
              )}
              <button
                type="button"
                onClick={downloadReport}
                disabled={reportBusy}
                className="top-link disabled:opacity-60"
              >
                {reportBusy ? 'Building...' : 'Download Report'}
              </button>
              <ThemeSwitch className="h-9 w-9" />
            </div>
          </div>
        </header>

        <main className="flex-1 px-4 pb-4 pt-4 sm:px-5 sm:pt-6">
          <ErrorBoundary>
            {view === 'overview'      && <OverviewView summary={summary} alerts={alerts} chains={chains} users={users} telemetry={telemetry} onOpen={openDrawerForUser} />}
            {view === 'endpoints'     && <EndpointsView onSelect={(ep) => setDrawerTarget({ user_id: ep.username, hostname: ep.hostname, device_id: ep.device_id })} />}
            {view === 'investigation' && <InvestigationView activity={filteredActivity} filters={filters} setFilters={setFilters} hosts={knownHosts} users={knownUsers} onSelectEvent={openDrawerForEvent} />}
            {view === 'hosts'         && <HostsView users={users} telemetry={telemetry} onOpen={openDrawerForUser} />}
            {view === 'alerts'        && <AlertsView alerts={alerts} onOpen={openDrawerForEvent} />}
            {view === 'incidents'     && <IncidentsView onSelect={(inc) => inc?.affected_endpoint && setDrawerTarget({ hostname: inc.affected_endpoint })} />}
            {view === 'heatmap'       && <Heatmap events={activity} />}
            {view === 'telemetry'     && <TelemetryView telemetry={telemetry} />}
            {!['overview','endpoints','investigation','hosts','alerts','incidents','heatmap','telemetry'].includes(view) && (
              <OverviewView summary={summary} alerts={alerts} chains={chains} users={users} telemetry={telemetry} onOpen={openDrawerForUser} />
            )}
          </ErrorBoundary>
        </main>
      </div>

      <InvestigationDrawer
        open={Boolean(drawerTarget)}
        target={drawerTarget}
        snapshot={snapshot}
        onClose={() => setDrawerTarget(null)}
      />

      {toast && !dismissedAlerts.has(toast.id) && (
        <div
          style={{ backgroundColor: 'hsl(var(--card))' }}
          className={`fixed right-5 top-24 z-40 max-w-sm rounded-xl border-l-[6px] border-y-2 border-r-2 p-4 shadow-[0_22px_56px_rgba(0,0,0,0.55)] transition-all duration-200 ${
            toast.level === 'critical'
              ? 'border-destructive border-y-destructive/40 border-r-destructive/40'
              : 'border-l-amber-500 border-y-amber-500/40 border-r-amber-500/40'
          }`}
        >
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className={`text-[11px] uppercase tracking-[0.26em] font-semibold ${toast.level === 'critical' ? 'text-destructive dark:text-rose-200' : 'text-amber-800 dark:text-amber-200'}`}>
                {toast.level === 'critical' ? 'Critical Incident' : 'Suspicious Activity'}
              </p>
              <p className="mt-1 font-display text-xl text-foreground">{toast.action}</p>
              <p className={`mt-2 text-sm ${toast.level === 'critical' ? 'text-destructive dark:text-rose-100' : 'text-amber-900 dark:text-amber-100'}`}>{toast.user}: {toast.reason}</p>
            </div>
            <button
              type="button"
              onClick={() => { dismissAlert(toast.id); setToast(null); }}
              aria-label="Dismiss alert"
              className="grid h-7 w-7 flex-none place-items-center rounded-full border border-border bg-card text-foreground/80 transition hover:bg-card/80 hover:text-foreground"
            >
              <span className="text-base leading-none">×</span>
            </button>
          </div>
        </div>
      )}

      <AssistantAgent
        onAsk={(message, context) => api.askAssistant(message, context)}
        onReset={() => api.resetAssistant()}
        context={{ view, ws_state: wsState, simulation_phase: snapshot?.simulation?.phase }}
      />
    </div>
  );
}

function viewTitle(view) {
  return {
    overview: 'Mission Overview',
    endpoints: 'Endpoint Fleet',
    investigation: 'Live Investigation',
    hosts: 'Host Inventory',
    alerts: 'Alert Queue',
    incidents: 'Incident Timeline',
    heatmap: 'Threat Heatmap',
    telemetry: 'Telemetry Health',
  }[view] || 'Security Operations Center';
}

// ---- Views ----

function OverviewView({ summary, alerts, chains, users, telemetry, onOpen }) {
  return (
    <div className="grid gap-5">
      <section className="grid gap-3 @2xl:grid-cols-2 @4xl:grid-cols-4 min-w-0">
        <SocCard label="Events" value={summary.total} tone="info" icon={<Stack />} />
        <SocCard label="Normal" value={summary.normal} tone="safe" icon={<Ghost />} />
        <SocCard label="Suspicious" value={summary.suspicious} tone="watch" icon={<TrendDown />} />
        <SocCard label="Critical" value={summary.critical} tone="danger" icon={<Alert />} />
      </section>

      <section className="grid gap-5 @5xl:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)] min-w-0">
        <Panel title="Active Hosts" eyebrow="Click any row to investigate">
          <div className="overflow-x-auto"><HostTable users={users} telemetry={telemetry} onSelect={onOpen} /></div>
        </Panel>
        <Panel title="Incident Queue" eyebrow="Active alerts">
          <div className="overflow-x-auto"><IncidentQueue alerts={alerts} onSelect={(a) => onOpen({ user_id: a.user_id })} /></div>
        </Panel>
      </section>

      <Panel title="Attack Chain Correlation" eyebrow="Multi-step incidents">
        {chains.length === 0 ? (
          <div className="rounded-xl border border-border/60 bg-card/40 p-4 text-sm text-muted-foreground">
            No correlated chain detected.
          </div>
        ) : (
          <div className="grid gap-3 lg:grid-cols-2">
            {chains.map((c) => (
              <article key={`${c.user_id}-${c.name}`} className="rounded-xl border border-orange-500/30 bg-orange-500/[0.06] p-3">
                <p className="font-display text-lg text-foreground">{c.name}</p>
                <p className="mt-1 text-sm text-muted-foreground">{c.explanation}</p>
                <p className="mt-2 text-xs text-orange-700 dark:text-amber-100">{c.user_id} · {c.severity}</p>
              </article>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}

function InvestigationView({ activity, filters, setFilters, hosts, users, onSelectEvent }) {
  return (
    <div className="grid gap-4">
      <EventFilters value={filters} onChange={setFilters} hosts={hosts} users={users} />
      <Panel title="Live Event Stream" eyebrow="Realtime · click to investigate">
        {activity.length === 0 && <Empty text="No events match the current filters." />}
        <div className="max-h-[560px] space-y-2 overflow-y-auto pr-1">
          {activity.slice(0, 80).map((e) => (
            <button
              key={e.event_id}
              type="button"
              onClick={() => onSelectEvent(e)}
              className="block w-full text-left"
            >
              <EventRow event={e} />
            </button>
          ))}
        </div>
      </Panel>
    </div>
  );
}

function HostsView({ users, telemetry, onOpen }) {
  return (
    <Panel title="Host Inventory" eyebrow="Click any host to open the investigation drawer">
      <div className="overflow-x-auto"><HostTable users={users} telemetry={telemetry} onSelect={onOpen} /></div>
    </Panel>
  );
}

function AlertsView({ alerts, onOpen }) {
  return (
    <Panel title="Alert Queue" eyebrow="Filter by severity bucket">
      <AlertQueueBySeverity alerts={alerts} onSelect={onOpen} />
    </Panel>
  );
}

function EndpointsView({ onSelect }) {
  return (
    <Panel title="Endpoint Fleet" eyebrow="All monitored systems · click to investigate">
      <EndpointGrid onSelect={onSelect} />
    </Panel>
  );
}

function IncidentsView({ onSelect }) {
  return (
    <Panel title="Incident Timeline" eyebrow="Grouped attack narratives">
      <IncidentTimeline onSelect={onSelect} />
    </Panel>
  );
}

function TelemetryView({ telemetry }) {
  return (
    <div className="grid gap-3 @3xl:grid-cols-2">
      <Panel title="Endpoint Identity" eyebrow="Forwarder">
        <Health label="Device" value={telemetry?.device_id || 'unknown'} />
        <Health label="Host" value={telemetry?.hostname || 'unknown'} />
        <Health label="User" value={telemetry?.username || 'unknown'} />
        <Health label="Monitor Root" value={telemetry?.monitor_root || 'live_watch'} />
      </Panel>
      <Panel title="Counters" eyebrow="Snapshot">
        <Health label="Events Observed" value={telemetry?.events_observed ?? 0} />
        <Health label="Tracked Files" value={telemetry?.tracked_files ?? 0} />
        <Health label="Tracked Ports" value={telemetry?.tracked_ports ?? 0} />
        <Health label="Tracked Processes" value={telemetry?.tracked_processes ?? 0} />
      </Panel>
      <Panel title="EventLog Reader" eyebrow="Windows-only telemetry depth">
        <Health label="Enabled" value={telemetry?.eventlog?.enabled ? 'yes' : 'no'} />
        <Health label="Ready" value={telemetry?.eventlog?.ready ? 'yes' : 'no'} />
        <Health label="Platform" value={telemetry?.eventlog?.platform || 'unknown'} />
        <Health label="4688 audit" value={telemetry?.eventlog?.policy?.audit_4688 == null ? 'unknown' : (telemetry?.eventlog?.policy?.audit_4688 ? 'on' : 'off')} />
        <Health label="cmdline in 4688" value={telemetry?.eventlog?.policy?.audit_cmdline ? 'on' : 'off'} />
        <Health label="ScriptBlock logging" value={telemetry?.eventlog?.policy?.scriptblock_logging ? 'on' : 'off'} />
        <Health label="Sysmon present" value={telemetry?.eventlog?.policy?.sysmon_present ? 'yes' : 'no'} />
        <Health label="Can read Security" value={telemetry?.eventlog?.policy?.can_read_security ? 'yes' : 'no'} />
        <Health label="Last 4688 RID" value={telemetry?.eventlog?.last_record_ids?.sec_4688 ?? 0} />
        <Health label="Last 4104 RID" value={telemetry?.eventlog?.last_record_ids?.ps_4104 ?? 0} />
        <Health label="Last Sysmon RID" value={telemetry?.eventlog?.last_record_ids?.sysmon_1 ?? 0} />
        {(telemetry?.eventlog?.warnings || []).map((w, i) => (
          <p key={i} className="mt-2 text-xs text-orange-700 dark:text-amber-200">{w}</p>
        ))}
      </Panel>
      <Panel title="Firewall Posture" eyebrow="Profile state">
        <Health label="Reachable" value={telemetry?.firewall?.reachable ? 'yes' : 'no'} />
        <Health label="Profiles Off" value={(telemetry?.firewall?.profiles_off ?? []).join(', ') || 'none'} />
        <Health label="Last Poll" value={telemetry?.firewall?.last_poll ?? 'n/a'} />
      </Panel>
    </div>
  );
}

// ---- Shared ----

function Panel({ eyebrow, title, children }) {
  return (
    <section className="panel flex flex-col min-w-0">
      <p className="text-[10px] uppercase tracking-[0.32em] text-muted-foreground">{eyebrow}</p>
      <h2 className="mt-1 font-display text-2xl text-foreground truncate">{title}</h2>
      <div className="mt-4 flex-1 min-w-0">{children}</div>
    </section>
  );
}

function SocCard({ label, value, tone, icon }) {
  return (
    <div className={`rounded-xl border p-4 ${TONE_BADGE[tone] || TONE_BADGE.info}`}>
      <div className="flex items-center justify-between">
        <span className="text-[10px] uppercase tracking-[0.24em]">{label}</span>
        {icon}
      </div>
      <p className="mt-3 font-display text-4xl text-foreground">{value}</p>
    </div>
  );
}

function EventRow({ event }) {
  const tone = event.status === 'CRITICAL THREAT' ? 'danger' : event.status === 'Suspicious' ? 'watch' : 'safe';
  const user = displayEventUser(event);
  // Bump visual weight on non-safe events so analysts can spot them at a
  // glance: thicker left stripe + saturated bg + pulsing dot for critical.
  const stripe = tone === 'danger'
    ? 'border-l-[6px] border-l-destructive bg-rose-100/90 dark:bg-rose-950/70 ring-1 ring-destructive/30'
    : tone === 'watch'
      ? 'border-l-[6px] border-l-amber-500 bg-amber-100/85 dark:bg-amber-950/55 ring-1 ring-amber-500/30'
      : '';
  const sevLabelClass = tone === 'danger'
    ? 'rounded-full bg-destructive px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-white'
    : tone === 'watch'
      ? 'rounded-full bg-amber-500 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.16em] text-amber-950'
      : '';
  return (
    <article className={`rounded-xl border p-3 transition hover:translate-x-[2px] ${TONE_BADGE[tone] || TONE_BADGE.safe} ${stripe}`}>
      <div className="grid gap-2 md:grid-cols-[110px_120px_120px_1fr_120px] md:items-center">
        <span className="flex items-center gap-2 font-mono text-[11px]">
          {tone === 'danger' && (
            <span className="inline-block h-2 w-2 animate-pulse rounded-full bg-destructive shadow-[0_0_10px_rgba(244,63,94,0.8)]" />
          )}
          {tone === 'watch' && (
            <span className="inline-block h-2 w-2 rounded-full bg-amber-500 shadow-[0_0_8px_rgba(245,158,11,0.7)]" />
          )}
          {new Date(event.timestamp).toLocaleTimeString()}
        </span>
        <span className="truncate font-display text-base text-foreground">{user}</span>
        <span className="truncate text-xs opacity-75">{event.hostname || event.device_id || 'endpoint'}</span>
        <span className="truncate text-sm">{event.feature_vector?.action_type}</span>
        <span className={`text-right text-[10px] uppercase tracking-[0.18em] ${sevLabelClass ? '' : ''}`}>
          {tone !== 'safe'
            ? <span className={sevLabelClass}>{tone === 'danger' ? 'Critical' : 'Suspicious'}</span>
            : event.source}
        </span>
      </div>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-[10px] uppercase tracking-[0.18em]">
        <span>{event.severity || event.status}</span>
        <span>{event.metadata?.classifier_tag || 'event'}</span>
        {(event.metadata?.system_account || event.metadata?.noise_exempt) && <span>system</span>}
        {event.metadata?.soc_admin_action && <span className="text-primary">analyst action</span>}
        {event.metadata?.target_user && (
          <span className="rounded-full border border-primary/40 bg-primary/10 px-2 py-0.5 text-primary">
            {event.metadata?.target_user_op === 'delete' ? 'deleted' : 'created'} → {event.metadata.target_user}
          </span>
        )}
        {event.repeat_label && <span>{event.repeat_label}</span>}
      </div>
      {event.metadata?.cmdline && (
        <pre className="mt-2 overflow-x-auto rounded-md border border-border/60 bg-background/70 px-2 py-1 font-mono text-[11px] text-foreground">{event.metadata.cmdline}</pre>
      )}
      {(event.reasons || []).length > 0 && (
        <p className="mt-2 truncate text-xs opacity-80">{event.reasons[0]}</p>
      )}
    </article>
  );
}

function displayEventUser(event) {
  const user = event.username || event.user_id || 'unknown';
  if (/^S-\d-\d+/i.test(user)) return event.metadata?.process_username || 'unknown_sid';
  const m = /^ghost_?0*(\d+)$/i.exec(user);
  return m ? `ghostuser_${String(m[1]).padStart(2, '0')}` : user;
}

function Health({ label, value }) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-lg border border-border/60 bg-card/40 px-3 py-2">
      <span className="text-[10px] uppercase tracking-[0.18em] text-muted-foreground">{label}</span>
      <span className="truncate text-right text-sm text-foreground">{String(value)}</span>
    </div>
  );
}

function StatusPill({ tone, icon, children }) {
  return (
    <span className={`inline-flex items-center gap-2 rounded-full border px-3 py-2 ${TONE_BADGE[tone] || TONE_BADGE.info}`}>
      {icon}
      {children}
    </span>
  );
}

function Empty({ text }) {
  return <div className="rounded-xl border border-border/60 bg-card/40 p-4 text-sm text-muted-foreground">{text}</div>;
}

function canPlaySound(memory, level, family) {
  const now = Date.now();
  const levelKey = level === 'critical' ? 'criticalAt' : 'suspiciousAt';
  if (now - (memory[levelKey] || 0) < SOUND_COOLDOWN_MS[level]) return false;
  const familyLast = memory.families.get(family) || 0;
  if (now - familyLast < SOUND_COOLDOWN_MS[level]) return false;
  memory[levelKey] = now;
  memory.families.set(family, now);
  return true;
}

function playAlertTone(level = 'critical') {
  try {
    const Ctx = window.AudioContext || window.webkitAudioContext;
    const ctx = new Ctx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.value = level === 'critical' ? 880 : 520;
    // Same waveform/timing — louder peak (~3x) so it cuts through music.
    gain.gain.setValueAtTime(0.001, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(level === 'critical' ? 0.25 : 0.12, ctx.currentTime + 0.025);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + (level === 'critical' ? 0.55 : 0.28));
    osc.connect(gain); gain.connect(ctx.destination);
    osc.start(); osc.stop(ctx.currentTime + (level === 'critical' ? 0.6 : 0.32));
  } catch { /* ignore */ }
}
