import * as React from 'react';
import {
    Bell,
    ChevronLeft,
    ChevronRight,
    Cpu,
    Flame,
    Gauge,
    History,
    LayoutDashboard,
    LogOut,
    Menu,
    Radar,
    Radio,
    ShieldAlert,
    Users,
    X,
} from 'lucide-react';
import { cn } from '@/lib/utils';

const NAV = [
    { id: 'overview', name: 'Mission Overview', icon: Gauge },
    { id: 'endpoints', name: 'Endpoints', icon: Users },
    { id: 'investigation', name: 'Investigation', icon: Radar },
    { id: 'hosts', name: 'Hosts', icon: Cpu },
    { id: 'alerts', name: 'Alert Queue', icon: Bell },
    { id: 'incidents', name: 'Incidents', icon: History },
    { id: 'heatmap', name: 'Threat Heatmap', icon: Flame },
    { id: 'telemetry', name: 'Telemetry Health', icon: Radio },
];

export function SocSidebar({
    active,
    onSelect,
    wsState,
    simulationPhase,
    collapsed: collapsedProp,
    onToggleCollapsed,
    onLogout,
}) {
    const [isOpen, setIsOpen] = React.useState(false);
    const [internalCollapsed, setInternalCollapsed] = React.useState(false);
    const isCollapsed = typeof collapsedProp === 'boolean' ? collapsedProp : internalCollapsed;

    React.useEffect(() => {
        const handleResize = () => {
            setIsOpen(window.innerWidth >= 1024);
        };
        handleResize();
        window.addEventListener('resize', handleResize);
        return () => window.removeEventListener('resize', handleResize);
    }, []);

    const toggleSidebar = () => setIsOpen((v) => !v);
    const toggleCollapse = () => {
        if (onToggleCollapsed) onToggleCollapsed();
        else setInternalCollapsed((v) => !v);
    };

    const handleItemClick = (item) => {
        onSelect?.(item.id);
        if (window.innerWidth < 1024) setIsOpen(false);
    };

    const wsTone = wsState === 'open' ? 'safe' : 'watch';

    return (
        <div
            className={cn(
                'w-0 shrink-0 transition-[width] duration-300 ease-in-out',
                isCollapsed ? 'lg:w-20' : 'lg:w-72',
            )}
        >
            <button
                type="button"
                onClick={toggleSidebar}
                className="fixed left-4 top-[5.25rem] z-50 rounded-full border border-border/60 bg-background/90 p-2.5 text-foreground shadow-neon backdrop-blur lg:hidden"
                aria-label="Toggle sidebar"
            >
                {isOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>

            {isOpen && (
                <div
                    className="fixed inset-0 z-30 bg-background/40 backdrop-blur-sm lg:hidden"
                    onClick={toggleSidebar}
                    aria-hidden
                />
            )}

            <aside
                className={cn(
                    'hidden h-full flex-col border-r border-border/60 bg-background/92 backdrop-blur-xl lg:sticky lg:top-[5.5rem] lg:flex lg:h-[calc(100dvh-5.5rem)] transition-[width,transform] duration-300 ease-in-out',
                    isCollapsed ? 'lg:w-20' : 'lg:w-72',
                    isOpen &&
                        'fixed inset-y-0 left-0 z-40 flex w-72 shadow-neon lg:static lg:z-auto lg:shadow-none',
                )}
            >
                <div className="flex items-center justify-between border-b border-border/60 bg-card/40 px-4 py-4">
                    <div className={cn('flex items-center gap-3', isCollapsed && 'w-full justify-center')}>
                        <div className="grid h-10 w-10 place-items-center rounded-2xl border border-border/60 bg-card/70 shadow-neon">
                            <ShieldAlert className="h-5 w-5" />
                        </div>
                        {!isCollapsed && (
                            <div className="flex flex-col">
                                <span className="text-sm font-semibold text-foreground">GhostRanger</span>
                                <span className="text-xs text-muted-foreground">SOC Operations</span>
                            </div>
                        )}
                    </div>

                    <button
                        type="button"
                        onClick={toggleCollapse}
                        className="hidden rounded-full border border-border/60 bg-background/80 p-2 text-muted-foreground transition hover:text-foreground lg:inline-flex"
                        aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
                        title={isCollapsed ? 'Expand' : 'Collapse'}
                    >
                        {isCollapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
                    </button>
                </div>

                <nav className="flex-1 overflow-y-auto px-3 py-3">
                    <ul className="space-y-1">
                        {NAV.map((item) => {
                            const Icon = item.icon;
                            const isActive = active === item.id;
                            return (
                                <li key={item.id}>
                                    <button
                                        type="button"
                                        onClick={() => handleItemClick(item)}
                                        className={cn(
                                            'group relative flex w-full items-center gap-3 rounded-2xl border px-3 py-2 text-left text-sm transition',
                                            isActive
                                                ? 'border-border/80 bg-card/70 text-foreground shadow-neon'
                                                : 'border-transparent text-muted-foreground hover:border-border/50 hover:bg-card/40 hover:text-foreground',
                                            isCollapsed && 'justify-center px-2',
                                        )}
                                        title={isCollapsed ? item.name : undefined}
                                    >
                                        <Icon className={cn('h-4 w-4 flex-shrink-0', isActive ? 'text-foreground' : 'text-muted-foreground group-hover:text-foreground')} />
                                        {!isCollapsed && (
                                            <span className={cn('flex-1 truncate', isActive ? 'font-medium' : 'font-normal')}>{item.name}</span>
                                        )}
                                        {!isCollapsed && isActive && (
                                            <span className="ml-auto h-1.5 w-1.5 rounded-full bg-primary shadow-[0_0_8px_hsl(var(--primary)/0.7)]" />
                                        )}
                                        {isCollapsed && isActive && (
                                            <span className="pointer-events-none absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-primary shadow-[0_0_6px_hsl(var(--primary)/0.7)]" />
                                        )}
                                        {isCollapsed && (
                                            <div className="pointer-events-none absolute left-full top-1/2 z-50 ml-2 hidden -translate-y-1/2 whitespace-nowrap rounded-xl border border-border/60 bg-background/95 px-2.5 py-1 text-xs text-foreground shadow-neon backdrop-blur group-hover:block">
                                                {item.name}
                                            </div>
                                        )}
                                    </button>
                                </li>
                            );
                        })}
                    </ul>
                </nav>

                <div className="border-t border-border/60 p-3 space-y-2">
                    {!isCollapsed && (
                        <>
                            <StatusLine label="WebSocket" tone={wsTone} value={wsState || 'idle'} />
                            <StatusLine label="Simulation" tone={simulationPhase ? 'info' : 'safe'} value={simulationPhase || 'Idle'} />
                            <a
                                href="/dashboard"
                                className="block w-full rounded-2xl border border-border/60 bg-card/40 px-3 py-2 text-center text-[11px] uppercase tracking-[0.18em] text-muted-foreground transition hover:border-border/80 hover:text-foreground"
                            >
                                <LayoutDashboard className="mr-1.5 inline h-3.5 w-3.5 -translate-y-px" />
                                User Dashboard
                            </a>
                        </>
                    )}
                    {isCollapsed && (
                        <a
                            href="/dashboard"
                            className="grid h-10 w-full place-items-center rounded-2xl border border-border/60 bg-card/40 text-muted-foreground transition hover:border-border/80 hover:text-foreground"
                            title="User Dashboard"
                        >
                            <LayoutDashboard className="h-4 w-4" />
                        </a>
                    )}

                    <button
                        type="button"
                        onClick={onLogout}
                        disabled={!onLogout}
                        title={isCollapsed ? 'Sign out' : undefined}
                        aria-label="Sign out"
                        className={cn(
                            'flex w-full items-center gap-2 rounded-2xl border border-border/60 bg-background/70 px-3 py-2 text-sm text-muted-foreground transition hover:bg-card/40 hover:text-foreground disabled:cursor-not-allowed disabled:opacity-50',
                            isCollapsed ? 'justify-center px-2' : 'justify-start',
                        )}
                    >
                        <LogOut className="h-4 w-4 flex-shrink-0" />
                        {!isCollapsed && <span>Sign out</span>}
                    </button>
                </div>
            </aside>
        </div>
    );
}

function StatusLine({ label, tone, value }) {
    const dot = {
        safe: 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.6)]',
        info: 'bg-primary shadow-[0_0_8px_hsl(var(--primary)/0.6)]',
        watch: 'bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.65)]',
        danger: 'bg-destructive shadow-[0_0_8px_hsl(var(--destructive)/0.65)]',
    }[tone] || 'bg-muted-foreground';
    return (
        <div className="flex items-center gap-2 rounded-xl border border-border/60 bg-card/40 px-3 py-2">
            <span className={`h-2 w-2 rounded-full ${dot}`} />
            <div className="flex flex-1 items-center justify-between gap-2">
                <span className="text-[10px] uppercase tracking-[0.22em] text-muted-foreground">{label}</span>
                <span className="truncate text-[11px] font-medium text-foreground">{value}</span>
            </div>
        </div>
    );
}

export function useHashView(initial = 'overview') {
    const [view, setView] = React.useState(() => {
        const h = window.location.hash || '';
        const m = h.match(/^#\/?([\w-]+)/);
        return m ? m[1] : initial;
    });
    React.useEffect(() => {
        const onChange = () => {
            const m = (window.location.hash || '').match(/^#\/?([\w-]+)/);
            setView(m ? m[1] : initial);
        };
        window.addEventListener('hashchange', onChange);
        return () => window.removeEventListener('hashchange', onChange);
    }, [initial]);
    const navigate = (key) => {
        window.location.hash = `#/${key}`;
        setView(key);
    };
    return [view, navigate];
}
