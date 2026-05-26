import { Shield } from './icons.jsx';

export function UserMatrix({ users, selectedUser, onSelect }) {
  return (
    <section className="panel">
      <div className="mb-4 flex items-center gap-2">
        <Shield className="h-4 w-4 text-foreground" />
        <div>
          <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">Identity Watchlist</p>
          <h2 className="mt-1 font-display text-2xl text-foreground">User roster</h2>
        </div>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-1">
        {users.map((user, index) => {
          const selected = user.user_id === selectedUser;
          const label = `GhostUser ${index + 1}`;
          return (
            <button
              key={user.user_id}
              className={`w-full rounded-2xl border p-3 text-left transition ${selected
                ? 'border-border/80 bg-card/70'
                : 'border-border/60 bg-card/40 hover:border-border/80 hover:bg-card/60'
                }`}
              onClick={() => onSelect(user.user_id)}
            >
              <div className="flex items-center justify-between gap-3">
                <span className="font-display text-base text-foreground">{label}</span>
                <span className="text-xs text-muted-foreground">
                  {user.current_trust != null ? user.current_trust.toFixed(1) : '--'}
                </span>
              </div>
              <div className="mt-2 flex items-center justify-between gap-2 text-[11px] text-muted-foreground">
                <span>{user.events} events</span>
                <span>{user.last_status ?? 'Awaiting activity'}</span>
              </div>
            </button>
          );
        })}
      </div>
    </section>
  );
}
