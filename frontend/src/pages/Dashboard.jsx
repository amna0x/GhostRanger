import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { AnimatePresence, LayoutGroup, motion } from 'framer-motion';
import { api } from '../api/client.js';
import { usePoll } from '../hooks/usePoll.js';
import { useDashboardStream } from '../hooks/useDashboardStream.js';
import { useScrolled } from '../hooks/useScrolled.js';
import { CommandHeader } from '../components/CommandHeader.jsx';
import { TrustCommandCenter } from '../components/TrustCommandCenter.jsx';
import { SimulationControl } from '../components/SimulationControl.jsx';
import { MetricsRail } from '../components/MetricsRail.jsx';
import { TimelinePanel } from '../components/TimelinePanel.jsx';
import { ActivityStream } from '../components/ActivityStream.jsx';
import { AlertStack } from '../components/AlertStack.jsx';
import { BreachIntelBoard } from '../components/BreachIntelBoard.jsx';
import { UserMatrix } from '../components/UserMatrix.jsx';
import { OperationalControls } from '../components/OperationalControls.jsx';
import { LiveEventTerminal } from '../components/LiveEventTerminal.jsx';
import { HelpPanel } from '../components/HelpPanel.jsx';
import { AssistantAgent } from '../components/AssistantAgent.jsx';
import { countActiveRiskTiles } from '../services/dashboardSummary.js';
import { useAuth } from '../context/AuthContext.jsx';
import { useDashboardMotion } from '../hooks/useDashboardMotion.js';
import { LogUploadPanel } from '../components/LogUploadPanel.jsx';
import { GhostUserInvestigationPanel } from '../components/GhostUserInvestigationPanel.jsx';
import { BGPattern } from '@/components/ui/bg-pattern';
import { Sidebar } from '@/components/ui/sidebar-with-submenu';
import {
  Activity,
  Bell,
  Building2,
  BookOpen,
  FileUp,
  Gauge,
  HelpCircle,
  ShieldAlert,
  Terminal,
  Users,
} from 'lucide-react';

export function Dashboard() {
  const rootRef = useRef(null);
  const navigate = useNavigate();
  const { session, signOut } = useAuth();
  const [selectedUser, setSelectedUser] = useState('ghost_01');
  const [busy, setBusy] = useState(false);
  const [mode, setMode] = useState('Demo Mode');
  const [activeNav, setActiveNav] = useState('command');
  const [helpOpen, setHelpOpen] = useState(false);
  const [hasUpload, setHasUpload] = useState(false);
  const [simCompleted, setSimCompleted] = useState(false);
  // Trust ring "did the analyst hit Start in THIS tab session?" gate.
  // Mount default = false → hard reload resets to idle tone. Mode change
  // resets too. Backend reporting sim.running=true is NOT enough on its own;
  // a fresh tab should still show the idle palette until the operator hits
  // Start themselves.
  const [analystStarted, setAnalystStarted] = useState(false);
  // Real-time = LET, live SOC sounds, telemetry visuals.
  const isLiveMode = mode === 'Real-Time Analysis' || mode === 'Live Monitoring Mode';
  // Anything not realtime = log/replay flavor → Ghost Investigation Panel,
  // no live event terminal, no SOC sounds.
  const isLogMode = !isLiveMode;
  const scrolled = useScrolled(24);
  const pollFetch = useCallback(() => api.getDashboard(selectedUser), [selectedUser]);
  const stream = useDashboardStream({ pollFetch, pollMs: 1800 });
  const health = usePoll(api.health, 5000);

  const snapshot = stream.snapshot;
  const trust = snapshot?.trust ?? {};
  const rosterUserIds = useMemo(
    () => (snapshot?.users ?? []).map((u) => u.user_id).filter(Boolean),
    [snapshot?.users],
  );
  // In live modes, never render a stale ghost selection between snapshot hops.
  const selected = useMemo(() => {
    if (isLiveMode) {
      if (rosterUserIds.includes(selectedUser)) return selectedUser;
      if (trust?.focus_user && rosterUserIds.includes(trust.focus_user)) return trust.focus_user;
      if (rosterUserIds.length > 0) return rosterUserIds[0];
      if (snapshot?.telemetry?.username) return snapshot.telemetry.username;
      return selectedUser || trust?.focus_user || '';
    }
    return selectedUser || trust?.focus_user || 'ghost_01';
  }, [isLiveMode, rosterUserIds, selectedUser, snapshot?.telemetry?.username, trust?.focus_user]);
  const refetchDashboard = stream.refetch;

  const activeRiskTiles = useMemo(
    () => countActiveRiskTiles(snapshot?.breach_intelligence),
    [snapshot],
  );

  useDashboardMotion(rootRef, [busy, activeRiskTiles, snapshot?.simulation?.running]);

  // Keep state in sync with effective selection so polling/query params and UI
  // do not momentarily diverge when mode/roster changes.
  useEffect(() => {
    if (selected && selected !== selectedUser) {
      setSelectedUser(selected);
    }
  }, [selected, selectedUser]);

  const handleSelectUser = (userId) => {
    setSelectedUser(userId);
  };

  const runApi = async (fn, label) => {
    setBusy(true);
    try {
      await fn();
      await refetchDashboard();
    } catch (err) {
      console.error(`${label} failed`, err);
    } finally {
      setBusy(false);
    }
  };

  const wipeLocalSnapshot = () => {
    stream.applySnapshot({
      system_mode: mode,
      trust: { focus_user: selectedUser, trust_score: 100, min_trust: 100, avg_trust: 100, status: 'Normal', history: [] },
      simulation: { running: false, phase: 'Idle', events_emitted: 0, remaining_sec: 0, current_anomaly_pct: 0 },
      activity: [],
      alerts: [],
      users: [],
      metrics: null,
      breach_intelligence: null,
    });
    setHasUpload(false);
    setSimCompleted(false);
  };

  const handleStartSimulation = () => {
    setAnalystStarted(true);
    return runApi(() => api.startSimulation(), 'startSimulation');
  };
  const handleStopSimulation = () =>
    runApi(async () => {
      await api.stopSimulation();
      setSimCompleted(true);
    }, 'stopSimulation');
  const handleReset = () =>
    runApi(async () => {
      setAnalystStarted(false);
      wipeLocalSnapshot();
      await api.resetAll();
    }, 'resetAll');
  const handleRestart = () =>
    runApi(async () => {
      wipeLocalSnapshot();
      await api.resetAll();
      setAnalystStarted(true);
      await api.startSimulation();
    }, 'restart');

  const handleLogout = () => {
    signOut();
    navigate('/', { replace: true });
  };

  const handleModeChange = async (nextMode) => {
    if (nextMode === mode) return;
    setMode(nextMode);
    setBusy(true);
    setHasUpload(false);
    setSimCompleted(false);
    setAnalystStarted(false);
    // Hard-reset the visible dashboard before the backend round-trip so the
    // user sees trust snap to 100 immediately. Backend will then halt sim,
    // wipe detector state, and broadcast a fresh snapshot.
    const nextIsLiveMode = nextMode === 'Real-Time Analysis' || nextMode === 'Live Monitoring Mode';
    stream.applySnapshot({
      system_mode: nextMode,
      trust: {
        focus_user: nextIsLiveMode ? null : selectedUser,
        trust_score: 100,
        min_trust: 100,
        avg_trust: 100,
        status: 'Normal',
        history: [],
      },
      simulation: { running: false, phase: 'Idle', events_emitted: 0, remaining_sec: 0, current_anomaly_pct: 0 },
      activity: [],
      alerts: [],
      users: [],
      metrics: null,
      breach_intelligence: null,
    });
    try {
      await api.setSystemMode(nextMode);
      await api.resetAll();
      await refetchDashboard();
    } catch (err) {
      console.error('setSystemMode failed', err);
    } finally {
      setBusy(false);
    }
  };

  const handleUploadProcessed = () => {
    setHasUpload(true);
    setSimCompleted(false);
    refetchDashboard();
  };

  const apiError = health.error;
  const streamError = stream.error;
  const backendOnline = health.data?.status === 'ok' || health.data?.status === 'degraded';
  const backendOffline = !!apiError || (!snapshot && !!streamError);
  const offlineError = apiError || streamError;

  useEffect(() => {
    const panelParam = new URLSearchParams(window.location.search).get('panel');
    if (panelParam === 'upload') {
      const uploadPanel = rootRef.current?.querySelector('[data-upload-anchor]');
      uploadPanel?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, []);

  // Clean slate on mount: wipe residual state from prior session/sign-in so
  // the dashboard always starts at 100% trust + empty queues.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        await api.resetAll();
        if (!cancelled) {
          stream.applySnapshot({
            system_mode: 'Demo Mode',
            trust: { focus_user: 'ghost_01', trust_score: 100, min_trust: 100, avg_trust: 100, status: 'Normal', history: [] },
            simulation: { running: false, phase: 'Idle', events_emitted: 0, remaining_sec: 0, current_anomaly_pct: 0 },
            activity: [],
            alerts: [],
            users: [],
            metrics: null,
            breach_intelligence: null,
          });
          await refetchDashboard();
        }
      } catch (err) {
        console.error('initial reset failed', err);
      }
    })();
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Watch simulation transition running → stopped to expose "Download Report".
  const wasRunningRef = useRef(false);
  useEffect(() => {
    const running = !!snapshot?.simulation?.running;
    if (wasRunningRef.current && !running && (snapshot?.simulation?.events_emitted ?? 0) > 0) {
      setSimCompleted(true);
    }
    wasRunningRef.current = running;
  }, [snapshot?.simulation?.running, snapshot?.simulation?.events_emitted]);

  // Sidebar scrollspy. Match new sidebar-with-submenu nav ids.
  useEffect(() => {
    const ids = ['command', 'simulation', 'upload', 'live', 'metrics', 'timeline', 'intel', 'users', 'alerts', 'help'];
    const elements = ids
      .map((id) => document.getElementById(id))
      .filter(Boolean);
    if (elements.length === 0) return;

    const compute = () => {
      const probeY = 120;
      let best = elements[0].id;
      let delta = Infinity;
      for (const el of elements) {
        const rect = el.getBoundingClientRect();
        const d = Math.abs(rect.top - probeY);
        if (rect.top <= probeY + 24 && d < delta) {
          delta = d;
          best = el.id;
        }
      }
      setActiveNav(best);
    };
    compute();
    let frame = 0;
    const onScroll = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(compute);
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    window.addEventListener('resize', onScroll);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('resize', onScroll);
    };
  }, []);

  const sidebarItems = useMemo(() => [
    { id: 'command', name: 'Command Deck', icon: Gauge, href: '#command' },
    {
      id: 'operations',
      name: 'Operations',
      icon: Activity,
      submenu: [
        { id: 'simulation', name: 'Simulation', href: '#simulation' },
        { id: 'upload', name: 'Upload Logs', href: '#upload', icon: FileUp },
      ],
    },
    {
      id: 'stream',
      name: 'Live Activity',
      icon: Terminal,
      submenu: [
        { id: 'live', name: 'Live Stream', href: '#live' },
        { id: 'metrics', name: 'Metrics', href: '#metrics' },
      ],
    },
    {
      id: 'intelligence',
      name: 'Intelligence',
      icon: ShieldAlert,
      submenu: [
        { id: 'timeline', name: 'Timeline', href: '#timeline' },
        { id: 'intel', name: 'Risk Intel', href: '#intel' },
      ],
    },
    { id: 'users', name: 'Users', icon: Users, href: '#users' },
    { id: 'alerts', name: 'Alerts', icon: Bell, href: '#alerts' },
  ], []);

  const sidebarFooter = useMemo(() => [
    { id: 'admin', name: 'SOC Admin', icon: Building2, href: '/admin' },
    { id: 'team', name: 'Team', icon: Users, href: '/team' },
    { id: 'help', name: 'Help', icon: HelpCircle, href: '#help' },
    { id: 'docs', name: 'API Docs', icon: BookOpen, href: 'http://localhost:8000/docs' },
  ], []);

  const openUtilityTab = (href) => {
    const tab = window.open(href, '_blank', 'noopener,noreferrer');
    if (tab) tab.opener = null;
  };

  const handleSidebarSelect = (id, item) => {
    if (item?.href?.startsWith('http')) {
      openUtilityTab(item.href);
      return;
    }
    if (item?.href === '/admin') {
      openUtilityTab('/admin');
      return;
    }
    if (item?.href === '/team') {
      openUtilityTab('/team');
      return;
    }
    if (id === 'help') {
      setHelpOpen(true);
      return;
    }
    setActiveNav(id);
    if (item?.href?.startsWith('#')) {
      const target = document.getElementById(item.href.slice(1));
      target?.scrollIntoView({ behavior: 'smooth', block: 'start' });
      window.history.replaceState(null, '', item.href);
    }
  };

  // Keep local mode in sync with the backend snapshot so a reload or external
  // mode switch reflects in the UI without forcing an extra round trip.
  useEffect(() => {
    const backendMode = snapshot?.system_mode;
    if (backendMode && backendMode !== mode) {
      setMode(backendMode);
    }
  }, [snapshot?.system_mode, mode]);

  return (
    <div ref={rootRef} className="relative isolate min-h-screen bg-background text-foreground">
      <BGPattern
        variant="grid"
        mask="fade-edges"
        size={72}
        fill="hsl(var(--foreground) / 0.14)"
        className="opacity-[0.85]"
      />
      <CommandHeader
        healthy={!backendOffline && backendOnline}
        simulation={snapshot?.simulation}
        onLogout={handleLogout}
        scrolled={scrolled}
        mode={snapshot?.system_mode || mode}
        dataset={snapshot?.dataset}
      />
      <div aria-hidden className="h-[5.5rem]" />
      {backendOffline && <OfflineNotice error={offlineError} />}
      <main className="relative mx-auto w-full pb-10 pt-6 pl-0 pr-3 lg:pr-5 lg:pt-8">
        <div className="flex flex-col gap-4 lg:flex-row lg:gap-5">
          <Sidebar
            items={sidebarItems}
            footer={sidebarFooter}
            active={activeNav}
            onSelect={handleSidebarSelect}
            profile={{ name: session?.displayName || 'demo', role: 'Operator', email: session?.email }}
            brand={{ title: 'GhostRanger', subtitle: 'Threat Command' }}
            initialExpandedIds={['operations', 'stream', 'intelligence']}
            onLogout={handleLogout}
            asideClassName="lg:top-[5.5rem] lg:h-[calc(100dvh-5.5rem)]"
          />
          <LayoutGroup>
            <motion.div layout className="@container flex min-w-0 flex-1 flex-col gap-5">
              {backendOffline && !snapshot && <BackendOfflineState error={offlineError} />}
              <AnimatePresence initial={false}>
                {hasUpload && isLogMode && (snapshot?.users?.length ?? 0) > 0 && (
                  <motion.div
                    key="roster"
                    layout
                    initial={{ opacity: 0, y: -8, height: 0 }}
                    animate={{ opacity: 1, y: 0, height: 'auto' }}
                    exit={{ opacity: 0, y: -8, height: 0 }}
                    transition={{ duration: 0.32, ease: [0.22, 1, 0.36, 1] }}
                    className="scroll-mt-28 overflow-hidden"
                  >
                    <div className="rounded-2xl border border-border/60 bg-card/40 px-3 py-2">
                      <p className="text-[10px] uppercase tracking-[0.3em] text-muted-foreground">Ghost User Roster</p>
                      <div className="mt-1 flex flex-wrap gap-2">
                        {(snapshot?.users ?? []).map((u) => {
                          const active = u.user_id === selected;
                          const tone = u.last_status === 'CRITICAL THREAT'
                            ? 'border-rose-400/40 text-rose-200'
                            : u.last_status === 'Suspicious'
                              ? 'border-amber-400/40 text-amber-200'
                              : 'border-border/60 text-muted-foreground';
                          return (
                            <button
                              key={u.user_id}
                              type="button"
                              onClick={() => handleSelectUser(u.user_id)}
                              className={`rounded-full border px-3 py-1 text-[11px] uppercase tracking-[0.16em] transition ${tone} ${active ? 'bg-foreground/10 text-foreground ring-1 ring-foreground/40' : 'bg-card/40 hover:bg-card/70 hover:text-foreground'}`}
                              title={`${u.events ?? 0} events · trust ${u.current_trust != null ? u.current_trust.toFixed(1) : '--'}`}
                            >
                              {u.user_id} · {u.current_trust != null ? u.current_trust.toFixed(0) : '--'}
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>

              <motion.section layout id="command" className="flex scroll-mt-28 flex-col gap-5">
                <TrustCommandCenter
                  trust={trust}
                  simulation={snapshot?.simulation}
                  activeTiles={activeRiskTiles}
                  mode={mode}
                  onModeChange={handleModeChange}
                  users={snapshot?.users ?? []}
                  selectedUser={selected}
                  onSelectUser={handleSelectUser}
                  analystStarted={analystStarted}
                />
                <motion.div layout id="simulation" className="flex flex-col gap-5 scroll-mt-28 min-w-0">
                  <AnimatePresence initial={false} mode="popLayout">
                    {mode !== 'Live Monitoring Mode' && (
                      <motion.div
                        key="sim-control"
                        layout
                        initial={{ opacity: 0, y: -8, height: 0 }}
                        animate={{ opacity: 1, y: 0, height: 'auto' }}
                        exit={{ opacity: 0, y: -8, height: 0 }}
                        transition={{ duration: 0.32, ease: [0.22, 1, 0.36, 1] }}
                        className="overflow-hidden"
                      >
                        <SimulationControl
                          busy={busy}
                          simulation={snapshot?.simulation}
                          onStart={handleStartSimulation}
                          onStop={handleStopSimulation}
                          onReset={handleReset}
                          onRestart={handleRestart}
                        />
                      </motion.div>
                    )}
                  </AnimatePresence>
                  <motion.div layout>
                    <OperationalControls
                      telemetry={snapshot?.telemetry}
                      simulation={snapshot?.simulation}
                      busy={busy}
                      mode={mode}
                      focusUser={selected}
                      onRefresh={refetchDashboard}
                      showInjection={isLiveMode}
                    />
                  </motion.div>
                </motion.div>
              </motion.section>

              <motion.div layout id="upload" data-upload-anchor className="scroll-mt-28">
                <LogUploadPanel
                  onProcessed={handleUploadProcessed}
                  showReportDownload={simCompleted && !snapshot?.simulation?.running}
                  activeDataset={snapshot?.dataset}
                  simulation={snapshot?.simulation}
                  mode={mode}
                />
              </motion.div>

              <motion.div layout id="live" className="scroll-mt-28">
                <AnimatePresence mode="wait" initial={false}>
                  {isLogMode ? (
                    <motion.div
                      key="ghost-panel"
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -8 }}
                      transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
                    >
                      <GhostUserInvestigationPanel
                        users={snapshot?.users ?? []}
                        activity={snapshot?.activity ?? []}
                        selectedUser={selected}
                        onSelectUser={handleSelectUser}
                      />
                    </motion.div>
                  ) : (
                    <motion.div
                      key="live-terminal"
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -8 }}
                      transition={{ duration: 0.28, ease: [0.22, 1, 0.36, 1] }}
                    >
                      <LiveEventTerminal activity={snapshot?.activity ?? []} />
                    </motion.div>
                  )}
                </AnimatePresence>
              </motion.div>

              <motion.div layout id="metrics" className="scroll-mt-28">
                <MetricsRail metrics={snapshot?.metrics} />
              </motion.div>

              <motion.div layout id="timeline" className="scroll-mt-28 min-w-0">
                <TimelinePanel history={trust?.history ?? []} />
              </motion.div>

              <motion.section layout>
                <div id="intel" className="scroll-mt-28 min-w-0">
                  <BreachIntelBoard board={snapshot?.breach_intelligence} />
                </div>
              </motion.section>

              <motion.section
                layout
                className={`grid gap-5 ${isLiveMode ? '@4xl:grid-cols-2' : '@4xl:grid-cols-2 @6xl:grid-cols-3'}`}
              >
                <AnimatePresence initial={false}>
                  {isLogMode && (snapshot?.users?.length ?? 0) > 0 && (
                    <motion.div
                      key="user-matrix"
                      layout
                      id="users"
                      initial={{ opacity: 0, scale: 0.97 }}
                      animate={{ opacity: 1, scale: 1 }}
                      exit={{ opacity: 0, scale: 0.97 }}
                      transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
                      className="scroll-mt-28 min-w-0"
                    >
                      <UserMatrix
                        users={snapshot?.users ?? []}
                        selectedUser={selected}
                        onSelect={handleSelectUser}
                      />
                    </motion.div>
                  )}
                </AnimatePresence>
                <motion.div layout id="activity" className="scroll-mt-28 min-w-0">
                  <ActivityStream activity={snapshot?.activity ?? []} />
                </motion.div>
                <motion.div layout id="alerts" className="scroll-mt-28 min-w-0">
                  <AlertStack alerts={snapshot?.alerts ?? []} />
                </motion.div>
              </motion.section>

              <div id="help" className="h-1 scroll-mt-28" aria-hidden />
            </motion.div>
          </LayoutGroup>
        </div>
      </main>
      <HelpPanel open={helpOpen} onOpenChange={setHelpOpen} />
      <AssistantAgent
        onAsk={(message, context) => api.askAssistant(message, context)}
        onReset={() => api.resetAssistant()}
        context={{ focus_user: selected, trust_score: trust?.trust_score, status: trust?.status }}
      />
    </div>
  );
}

function OfflineNotice({ error }) {
  return (
    <div className="mx-auto mt-4 w-full px-4 lg:px-6">
      <div className="rounded-2xl border border-border/60 bg-card/75 px-4 py-3 text-sm text-foreground shadow-sm backdrop-blur">
        <strong className="mr-2">Backend offline — retrying.</strong>
        <span className="text-muted-foreground">
          {error?.message || 'Polling will retry automatically.'} Start the API with <code>python main.py</code>.
        </span>
      </div>
    </div>
  );
}

function BackendOfflineState({ error }) {
  return (
    <section className="panel flex min-h-[18rem] flex-col justify-center gap-4 text-center">
      <div className="mx-auto grid h-12 w-12 place-items-center rounded-2xl border border-border/60 bg-card/70 text-primary">
        <Terminal className="h-5 w-5" />
      </div>
      <div>
        <p className="font-display text-xl font-semibold tracking-[0.02em] text-foreground">
          Backend offline — retrying
        </p>
        <p className="mx-auto mt-2 max-w-xl text-sm leading-6 text-muted-foreground">
          Dashboard data will return automatically when FastAPI is reachable again. Polling stays active.
        </p>
      </div>
      {error?.message && (
        <code className="mx-auto max-w-3xl rounded-xl border border-border/60 bg-background/60 px-3 py-2 text-xs text-muted-foreground">
          {error.message}
        </code>
      )}
    </section>
  );
}
