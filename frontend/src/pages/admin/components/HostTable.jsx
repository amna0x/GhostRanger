import { Cpu } from '../../../components/icons.jsx';
import { TONE_BADGE } from '../../../lib/theme.js';
import { formatUserHandle } from '../../../lib/labels.js';

export function HostTable({ users = [], telemetry, onSelect }) {
  if (!users.length) {
    return (
      <div className="rounded-xl border border-border/60 bg-card/40 p-4 text-sm text-muted-foreground">
        No active principals. Start simulation or live monitoring.
      </div>
    );
  }
  return (
    <div className="overflow-hidden rounded-xl border border-border/60">
      <table className="w-full text-left text-sm">
        <thead className="bg-card/60 text-[10px] uppercase tracking-[0.22em] text-muted-foreground">
          <tr>
            <th className="px-3 py-3">Principal</th>
            <th className="px-3 py-3">Host</th>
            <th className="px-3 py-3">Trust</th>
            <th className="px-3 py-3">Status</th>
            <th className="px-3 py-3">Events</th>
          </tr>
        </thead>
        <tbody>
          {users.map((u) => {
            const toneKey = u.tone || (u.last_status === 'CRITICAL THREAT' ? 'danger' : u.last_status === 'Suspicious' ? 'watch' : 'safe');
            return (
              <tr
                key={u.user_id}
                onClick={() => onSelect?.(u)}
                className="cursor-pointer border-t border-border/50 transition hover:bg-card/40"
              >
                <td className="px-3 py-3">
                  <span className="flex items-center gap-2 font-display text-base text-foreground">
                    <Cpu className="h-4 w-4 text-muted-foreground" />
                    {formatUserHandle(u.user_id)}
                  </span>
                </td>
                <td className="px-3 py-3 text-xs text-muted-foreground">{telemetry?.hostname || 'endpoint'}</td>
                <td className="px-3 py-3 font-display text-lg" style={{ color: u.color }}>
                  {Math.round(u.current_trust ?? 100)}
                </td>
                <td className="px-3 py-3">
                  <span className={`inline-flex rounded-full border px-2 py-0.5 text-[10px] uppercase tracking-[0.18em] ${TONE_BADGE[toneKey]}`}>
                    {u.last_status}
                  </span>
                </td>
                <td className="px-3 py-3 text-xs text-foreground/85">{u.events ?? 0}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
