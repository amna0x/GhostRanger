import { Filter, Search } from '../../../components/icons.jsx';

const STATUSES = ['All', 'Normal', 'Suspicious', 'CRITICAL THREAT'];
const SOURCES = ['All', 'simulation', 'psutil_process', 'winlog_4688', 'winlog_4104', 'winlog_sysmon', 'firewall_monitor', 'filesystem'];

export function EventFilters({ value, onChange, hosts = [], users = [] }) {
  const set = (patch) => onChange({ ...value, ...patch });
  return (
    <div className="grid gap-2 rounded-xl border border-border/60 bg-card/40 p-3 md:grid-cols-[1.4fr_0.8fr_0.9fr_0.9fr_0.9fr]">
      <label className="flex items-center gap-2 rounded-lg border border-border/60 bg-background/60 px-3 py-2">
        <Search className="h-4 w-4 text-muted-foreground" />
        <input
          type="text"
          value={value.query || ''}
          onChange={(e) => set({ query: e.target.value })}
          placeholder="Search cmdline / user / hostname / reason"
          className="w-full bg-transparent text-sm text-foreground outline-none placeholder:text-muted-foreground"
        />
      </label>
      <Select label="Status" value={value.status || 'All'} options={STATUSES} onChange={(v) => set({ status: v })} />
      <Select label="Source" value={value.source || 'All'} options={SOURCES} onChange={(v) => set({ source: v })} />
      <Select label="User" value={value.user || 'All'} options={['All', ...users]} onChange={(v) => set({ user: v })} />
      <Select label="Host" value={value.host || 'All'} options={['All', ...hosts]} onChange={(v) => set({ host: v })} />
    </div>
  );
}

function Select({ label, value, options, onChange }) {
  return (
    <label className="flex items-center gap-2 rounded-lg border border-border/60 bg-background/60 px-3 py-2 text-xs">
      <Filter className="h-3.5 w-3.5 text-muted-foreground" />
      <span className="text-[10px] uppercase tracking-[0.22em] text-muted-foreground">{label}</span>
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="ml-auto bg-transparent text-foreground outline-none"
      >
        {options.map((o) => (
          <option key={o} value={o} className="bg-background text-foreground">
            {o}
          </option>
        ))}
      </select>
    </label>
  );
}

export function applyEventFilters(events, filters) {
  if (!filters) return events;
  const q = (filters.query || '').trim().toLowerCase();
  const status = filters.status && filters.status !== 'All' ? filters.status : null;
  const source = filters.source && filters.source !== 'All' ? filters.source : null;
  const user = filters.user && filters.user !== 'All' ? filters.user : null;
  const host = filters.host && filters.host !== 'All' ? filters.host : null;
  return events.filter((e) => {
    if (status && e.status !== status) return false;
    if (source && e.source !== source) return false;
    if (user && e.user_id !== user) return false;
    if (host && e.hostname !== host) return false;
    if (q) {
      const blob = [
        e.user_id, e.hostname, e.event_type,
        e.feature_vector?.action_type,
        e.metadata?.command, e.metadata?.cmdline, e.metadata?.parent_name,
        ...(e.reasons || []),
      ].filter(Boolean).join(' ').toLowerCase();
      if (!blob.includes(q)) return false;
    }
    return true;
  });
}
