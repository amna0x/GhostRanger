import { Clock, Stack } from './icons.jsx';
import { formatUserHandle } from '../lib/labels.js';

export function ActivityStream({ activity }) {
  return (
    <section className="panel">
      <div className="mb-4 flex items-center gap-2">
        <Stack className="h-4 w-4 text-foreground" />
        <div>
          <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">Live Activity Feed</p>
          <h2 className="mt-1 font-display text-2xl text-foreground">Behavior stream</h2>
        </div>
      </div>
      <div className="max-h-[430px] space-y-3 overflow-y-auto pr-1">
        {activity.map((item) => (
          <article key={item.event_id} className="rounded-3xl border border-border/60 bg-card/40 p-4">
            <div className="flex items-center justify-between gap-3">
              <span className="font-display text-lg text-foreground">{formatUserHandle(item.user_id)}</span>
              <span className="rounded-full bg-card/60 px-2 py-1 text-[10px] uppercase tracking-[0.28em] text-muted-foreground">
                {item.feature_vector.action_type}
              </span>
            </div>
            <p className="mt-2 text-sm text-muted-foreground">
              IP {item.feature_vector.location_ip} / resource sensitivity {item.feature_vector.resource_importance} /
              session {item.feature_vector.session_duration_sec}s
            </p>
            {(item.risk_categories ?? []).length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {item.risk_categories.map((category) => (
                  <span key={category} className="rounded-full bg-card/60 px-2.5 py-1 text-[11px] text-muted-foreground">
                    {category}
                  </span>
                ))}
              </div>
            )}
            <div className="mt-3 flex items-center justify-between text-xs text-muted-foreground">
              <span className="flex items-center gap-1">
                <Clock className="h-3.5 w-3.5" />
                {formatTime(item.timestamp)}
              </span>
              <span>Trust {item.trust_score?.toFixed(1)}</span>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

function formatTime(value) {
  if (!value) return '--';
  return new Date(value).toLocaleTimeString();
}
