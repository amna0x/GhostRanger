'use client'

import * as React from 'react'
import {
    ChevronDown,
    ChevronLeft,
    ChevronRight,
    LogOut,
    Menu,
    X,
} from 'lucide-react'
import type { LucideIcon } from 'lucide-react'

import { cn } from '@/lib/utils'

export interface SidebarSubItem {
    id: string
    name: string
    href?: string
    icon?: LucideIcon
    disabled?: boolean
    badge?: string
}

export interface SidebarItem {
    id: string
    name: string
    icon: LucideIcon
    href?: string
    badge?: string
    disabled?: boolean
    submenu?: SidebarSubItem[]
}

export interface SidebarProfile {
    name?: string
    role?: string
    email?: string
    avatarUrl?: string
}

export interface SidebarStatusLine {
    label: string
    value: string
    tone?: 'safe' | 'watch' | 'danger' | 'info'
}

export interface SidebarProps {
    items: SidebarItem[]
    footer?: SidebarItem[]
    profile?: SidebarProfile
    onLogout?: () => void
    active?: string
    onSelect?: (id: string, item: SidebarItem | SidebarSubItem) => void
    brand?: { title: string; subtitle?: string; icon?: LucideIcon }
    statusLines?: SidebarStatusLine[]
    className?: string
    asideClassName?: string
    initialExpandedIds?: string[]
    collapsible?: boolean
}

const toneDot: Record<NonNullable<SidebarStatusLine['tone']>, string> = {
    safe: 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.6)]',
    info: 'bg-primary shadow-[0_0_8px_hsl(var(--primary)/0.6)]',
    watch: 'bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.65)]',
    danger: 'bg-destructive shadow-[0_0_8px_hsl(var(--destructive)/0.65)]',
}

function Submenu({
    item,
    active,
    isCollapsed,
    onSelect,
    defaultOpen,
}: {
    item: SidebarItem
    active?: string
    isCollapsed: boolean
    onSelect?: (id: string, item: SidebarItem | SidebarSubItem) => void
    defaultOpen?: boolean
}) {
    const childActive = item.submenu?.some((s) => s.id === active) ?? false
    const [open, setOpen] = React.useState(defaultOpen ?? childActive)

    React.useEffect(() => {
        if (childActive) setOpen(true)
    }, [childActive])

    const Icon = item.icon

    if (isCollapsed) {
        return (
            <button
                type="button"
                onClick={() => onSelect?.(item.id, item)}
                className={cn(
                    'group relative flex w-full items-center justify-center gap-3 rounded-2xl border px-2 py-2 text-sm transition-colors',
                    childActive
                        ? 'border-border/80 bg-card/70 text-foreground shadow-neon'
                        : 'border-transparent text-muted-foreground hover:border-border/50 hover:bg-card/40 hover:text-foreground',
                )}
                title={item.name}
            >
                <Icon className="h-4 w-4 flex-shrink-0" />
                <span className="pointer-events-none absolute left-full top-1/2 z-50 ml-2 hidden -translate-y-1/2 whitespace-nowrap rounded-xl border border-border/60 bg-background/95 px-2.5 py-1 text-xs text-foreground shadow-neon backdrop-blur group-hover:block">
                    {item.name}
                </span>
            </button>
        )
    }

    return (
        <div>
            <button
                type="button"
                onClick={() => setOpen((v) => !v)}
                aria-expanded={open}
                aria-controls={`submenu-${item.id}`}
                className={cn(
                    'flex w-full items-center justify-between gap-3 rounded-2xl border px-3 py-2 text-left text-sm transition-colors',
                    childActive
                        ? 'border-border/60 bg-card/40 text-foreground'
                        : 'border-transparent text-muted-foreground hover:border-border/50 hover:bg-card/40 hover:text-foreground',
                )}
            >
                <span className="flex min-w-0 items-center gap-3">
                    <Icon className="h-4 w-4 flex-shrink-0" />
                    <span className="truncate">{item.name}</span>
                </span>
                <ChevronDown
                    className={cn('h-4 w-4 flex-shrink-0 transition-transform duration-200', open && 'rotate-180')}
                />
            </button>
            <div
                id={`submenu-${item.id}`}
                className={cn(
                    'grid overflow-hidden transition-[grid-template-rows,opacity] duration-300 ease-out',
                    open ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0',
                )}
            >
                <ul className="min-h-0 ml-4 mt-1 space-y-1 border-l border-border/60 pl-2 text-sm">
                    {item.submenu!.map((sub) => {
                        const isActive = active === sub.id
                        const SubIcon = sub.icon
                        return (
                            <li key={sub.id}>
                                <button
                                    type="button"
                                    disabled={sub.disabled}
                                    onClick={() => !sub.disabled && onSelect?.(sub.id, sub)}
                                    title={sub.disabled ? 'Switch to Enterprise Mode to enable' : undefined}
                                    className={cn(
                                        'group relative flex w-full items-center gap-2 rounded-xl px-2.5 py-1.5 text-left transition-colors',
                                        sub.disabled && 'cursor-not-allowed opacity-50',
                                        !sub.disabled && isActive && 'bg-card/60 text-foreground',
                                        !sub.disabled && !isActive && 'text-muted-foreground hover:bg-card/40 hover:text-foreground',
                                    )}
                                >
                                    {SubIcon && <SubIcon className="h-3.5 w-3.5 flex-shrink-0" />}
                                    <span className="truncate">{sub.name}</span>
                                    {sub.badge && (
                                        <span className="ml-auto rounded-full border border-border/60 bg-card/40 px-2 py-0.5 text-[9px] uppercase tracking-[0.16em]">
                                            {sub.badge}
                                        </span>
                                    )}
                                    {!sub.disabled && isActive && (
                                        <span className="ml-auto h-1.5 w-1.5 rounded-full bg-primary shadow-[0_0_8px_hsl(var(--primary)/0.7)]" />
                                    )}
                                </button>
                            </li>
                        )
                    })}
                </ul>
            </div>
        </div>
    )
}

function FlatItem({
    item,
    active,
    isCollapsed,
    onSelect,
}: {
    item: SidebarItem
    active?: string
    isCollapsed: boolean
    onSelect?: (id: string, item: SidebarItem | SidebarSubItem) => void
}) {
    const Icon = item.icon
    const isActive = active === item.id
    return (
        <button
            type="button"
            disabled={item.disabled}
            onClick={() => !item.disabled && onSelect?.(item.id, item)}
            className={cn(
                'group relative flex w-full items-center gap-3 rounded-2xl border px-3 py-2 text-left text-sm transition-colors',
                item.disabled && 'cursor-not-allowed opacity-50',
                !item.disabled && isActive
                    ? 'border-border/80 bg-card/70 text-foreground shadow-neon'
                    : 'border-transparent text-muted-foreground hover:border-border/50 hover:bg-card/40 hover:text-foreground',
                isCollapsed && 'justify-center px-2',
            )}
            title={isCollapsed ? item.name : undefined}
        >
            <Icon className="h-4 w-4 flex-shrink-0" />
            {!isCollapsed && (
                <span className="flex w-full min-w-0 items-center justify-between gap-2">
                    <span className={cn('truncate', isActive ? 'font-medium' : 'font-normal')}>{item.name}</span>
                    <span className="flex items-center gap-2">
                        {item.badge && (
                            <span className="rounded-full border border-border/50 bg-card/40 px-2 py-0.5 text-[10px] uppercase tracking-[0.12em] text-muted-foreground">
                                {item.badge}
                            </span>
                        )}
                        {isActive && (
                            <span className="h-1.5 w-1.5 rounded-full bg-primary shadow-[0_0_8px_hsl(var(--primary)/0.7)]" />
                        )}
                    </span>
                </span>
            )}
            {isCollapsed && isActive && (
                <span className="pointer-events-none absolute right-1.5 top-1.5 h-1.5 w-1.5 rounded-full bg-primary shadow-[0_0_6px_hsl(var(--primary)/0.7)]" />
            )}
            {isCollapsed && (
                <span className="pointer-events-none absolute left-full top-1/2 z-50 ml-2 hidden -translate-y-1/2 whitespace-nowrap rounded-xl border border-border/60 bg-background/95 px-2.5 py-1 text-xs text-foreground shadow-neon backdrop-blur group-hover:block">
                    {item.name}
                </span>
            )}
        </button>
    )
}

function StatusLine({ line, compact = false }: { line: SidebarStatusLine; compact?: boolean }) {
    const dot = toneDot[line.tone || 'info']
    if (compact) {
        return (
            <div
                className="flex h-10 w-full items-center justify-center rounded-xl border border-border/60 bg-card/40"
                title={`${line.label}: ${line.value}`}
                aria-label={`${line.label}: ${line.value}`}
            >
                <span className={cn('h-2 w-2 rounded-full', dot)} />
            </div>
        )
    }
    return (
        <div className="flex items-center gap-2 rounded-xl border border-border/60 bg-card/40 px-3 py-2">
            <span className={cn('h-2 w-2 rounded-full', dot)} />
            <div className="flex flex-1 items-center justify-between gap-2">
                <span className="text-[10px] uppercase tracking-[0.22em] text-muted-foreground">{line.label}</span>
                <span className="truncate text-[11px] font-medium text-foreground">{line.value}</span>
            </div>
        </div>
    )
}

export function Sidebar({
    items,
    footer = [],
    profile,
    onLogout,
    active,
    onSelect,
    brand,
    statusLines,
    className,
    asideClassName,
    initialExpandedIds,
    collapsible = true,
}: SidebarProps) {
    const [isMobileOpen, setIsMobileOpen] = React.useState(false)
    const [isCollapsed, setIsCollapsed] = React.useState(false)
    const [profileOpen, setProfileOpen] = React.useState(false)
    const profileRef = React.useRef<HTMLDivElement | null>(null)

    React.useEffect(() => {
        const handleResize = () => {
            if (window.innerWidth >= 1024) setIsMobileOpen(false)
        }
        handleResize()
        window.addEventListener('resize', handleResize)
        return () => window.removeEventListener('resize', handleResize)
    }, [])

    React.useEffect(() => {
        const handleClick = (e: MouseEvent) => {
            if (profileRef.current && !profileRef.current.contains(e.target as Node)) {
                setProfileOpen(false)
            }
        }
        document.addEventListener('click', handleClick)
        return () => document.removeEventListener('click', handleClick)
    }, [])

    // Charts re-measure on `resize`. Only fire ONCE the width transition
    // has settled (see onTransitionEnd below) — firing during the animation
    // forced a synchronous reflow every frame, which is the visible "snap".
    React.useEffect(() => {
        if (typeof window === 'undefined' || isCollapsed) return
        // Mobile drawer open/close has no width transition to ride; settle once.
        const settleTimer = window.setTimeout(
            () => window.dispatchEvent(new Event('resize')),
            320,
        )
        return () => window.clearTimeout(settleTimer)
    }, [isMobileOpen, isCollapsed])

    const handleSelect = (id: string, it: SidebarItem | SidebarSubItem) => {
        onSelect?.(id, it)
        if (window.innerWidth < 1024) setIsMobileOpen(false)
    }

    const BrandIcon = brand?.icon
    const initial = (profile?.name || 'GR').trim().slice(0, 2).toUpperCase()
    const initialExpanded = React.useMemo(() => new Set(initialExpandedIds ?? []), [initialExpandedIds])

    return (
        <div
            className={cn(
                'w-0 shrink-0 transition-[width] duration-[320ms] ease-[cubic-bezier(0.32,0.72,0,1)] motion-reduce:transition-none',
                isCollapsed ? 'lg:w-20' : 'lg:w-72',
                className,
            )}
            onTransitionEnd={(event) => {
                if (event.propertyName === 'width') {
                    window.dispatchEvent(new Event('resize'))
                }
            }}
        >
            <button
                type="button"
                onClick={() => setIsMobileOpen((v) => !v)}
                className="fixed left-4 top-[5.25rem] z-50 rounded-full border border-border/60 bg-background/90 p-2.5 text-foreground shadow-neon backdrop-blur lg:hidden"
                aria-label="Toggle sidebar"
            >
                {isMobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>

            {isMobileOpen && (
                <div
                    className="fixed inset-0 z-30 bg-background/70 backdrop-blur-sm lg:hidden"
                    onClick={() => setIsMobileOpen(false)}
                    aria-hidden
                />
            )}

            <aside
                className={cn(
                    'hidden h-full flex-col border-r border-border/60 bg-background/92 backdrop-blur-xl lg:fixed lg:left-0 lg:top-0 lg:z-30 lg:flex lg:h-screen transition-[width] duration-[320ms] ease-[cubic-bezier(0.32,0.72,0,1)] motion-reduce:transition-none',
                    isCollapsed ? 'lg:w-20' : 'lg:w-72',
                    asideClassName,
                    isMobileOpen &&
                    'fixed inset-y-0 left-0 z-40 flex w-72 shadow-neon lg:shadow-none',
                )}
            >
                <div className={cn('flex items-center justify-between border-b border-border/60 bg-card/40 px-3 py-3 gap-2', isCollapsed && 'flex-col items-center gap-2 px-2')}>
                    <div ref={profileRef} className={cn('relative flex min-w-0 flex-1 items-center gap-3', isCollapsed && 'w-full justify-center')}>
                        <button
                            type="button"
                            onClick={() => setProfileOpen((v) => !v)}
                            className={cn(
                                'grid h-10 w-10 flex-shrink-0 place-items-center rounded-2xl border border-border/60 bg-card/70 text-xs font-semibold text-foreground shadow-neon transition hover:bg-card',
                                isCollapsed && 'h-11 w-11 rounded-full',
                            )}
                            aria-haspopup="menu"
                            aria-expanded={profileOpen}
                        >
                            {profile?.avatarUrl ? (
                                <img src={profile.avatarUrl} alt="" className="h-9 w-9 rounded-xl object-cover" />
                            ) : BrandIcon ? (
                                <BrandIcon className="h-5 w-5" />
                            ) : (
                                <span>{initial}</span>
                            )}
                        </button>
                        {!isCollapsed && (
                            <div className="flex min-w-0 flex-col">
                                <span className="truncate text-sm font-semibold text-foreground">{profile?.name || brand?.title || 'GhostRanger'}</span>
                                <span className="truncate text-xs text-muted-foreground">{profile?.role || brand?.subtitle || 'Operator'}</span>
                            </div>
                        )}

                        {profileOpen && !isCollapsed && (
                            <div
                                role="menu"
                                className="absolute left-0 top-12 z-30 w-64 rounded-2xl border border-border/60 bg-background/95 p-2 text-sm text-muted-foreground shadow-neon backdrop-blur"
                            >
                                {profile?.email && (
                                    <span className="block truncate px-2 py-2 text-xs text-muted-foreground/80">{profile.email}</span>
                                )}
                                <button
                                    type="button"
                                    className="block w-full rounded-xl px-2 py-2 text-left text-foreground/80 transition hover:bg-card/40 hover:text-foreground"
                                    onClick={() => setProfileOpen(false)}
                                >
                                    Switch identity
                                </button>
                                {onLogout && (
                                    <button
                                        type="button"
                                        onClick={() => { onLogout(); setProfileOpen(false) }}
                                        className="block w-full rounded-xl px-2 py-2 text-left text-foreground/80 transition hover:bg-card/40 hover:text-foreground"
                                    >
                                        Sign out
                                    </button>
                                )}
                            </div>
                        )}
                    </div>

                    {collapsible && (
                        <button
                            type="button"
                            onClick={() => setIsCollapsed((v) => !v)}
                            className="hidden flex-shrink-0 rounded-full border border-border/60 bg-background/80 p-1.5 text-muted-foreground transition hover:text-foreground ml-2 lg:inline-flex"
                            aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
                            title={isCollapsed ? 'Expand' : 'Collapse'}
                        >
                            {isCollapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
                        </button>
                    )}
                </div>

                <nav className="flex-1 overflow-y-auto overflow-x-hidden px-3 py-3">
                    <ul className="space-y-1">
                        {items.map((item) => (
                            <li key={item.id}>
                                {item.submenu && item.submenu.length > 0 ? (
                                    <Submenu
                                        item={item}
                                        active={active}
                                        isCollapsed={isCollapsed}
                                        onSelect={handleSelect}
                                        defaultOpen={initialExpanded.has(item.id)}
                                    />
                                ) : (
                                    <FlatItem item={item} active={active} isCollapsed={isCollapsed} onSelect={handleSelect} />
                                )}
                            </li>
                        ))}
                    </ul>
                </nav>

                {(footer.length > 0 || statusLines?.length || onLogout) && (
                    <div className="space-y-2 border-t border-border/60 p-3">
                        {statusLines && statusLines.map((line) => <StatusLine key={line.label} line={line} compact={isCollapsed} />)}
                        {footer.length > 0 && (
                            <ul className="space-y-1">
                                {footer.map((item) => (
                                    <li key={item.id}>
                                        <FlatItem item={item} active={active} isCollapsed={isCollapsed} onSelect={handleSelect} />
                                    </li>
                                ))}
                            </ul>
                        )}
                        {onLogout && (
                            <button
                                type="button"
                                onClick={onLogout}
                                title={isCollapsed ? 'Sign out' : undefined}
                                aria-label="Sign out"
                                className={cn(
                                    'flex w-full items-center gap-2 rounded-2xl border border-border/60 bg-background/70 px-3 py-2 text-sm text-muted-foreground transition hover:bg-card/40 hover:text-foreground',
                                    isCollapsed ? 'justify-center px-2' : 'justify-start',
                                )}
                            >
                                <LogOut className="h-4 w-4 flex-shrink-0" />
                                {!isCollapsed && <span>Sign out</span>}
                            </button>
                        )}
                    </div>
                )}
            </aside>
        </div>
    )
}

export default Sidebar
