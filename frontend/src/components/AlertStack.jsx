import { Alert, Pulse } from './icons.jsx';
import { formatUserHandle } from '../lib/labels.js';

export function AlertStack({ alerts }) {
  return (
    <section className="panel">
      <div className="mb-4 flex items-center gap-2">
        <Alert className="h-4 w-4 text-foreground" />
        <div>
          <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">Anomaly Alerts</p>
          <h2 className="mt-1 font-display text-2xl text-foreground">Detection queue</h2>
        </div>
      </div>

      <div className="max-h-[430px] space-y-3 overflow-y-auto pr-1">
        {alerts.map((alert) => (
          <article key={alert.event_id} className="rounded-3xl border border-border/60 bg-card/50 p-4">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="font-display text-lg text-foreground">{alert.status}</p>
                <p className="text-sm text-muted-foreground">{formatUserHandle(alert.user_id)}</p>
              </div>
              <div className="text-right">
                <p className="font-display text-2xl text-foreground">{alert.trust_score?.toFixed(1)}</p>
                <p className="text-[10px] uppercase tracking-[0.28em] text-muted-foreground">Trust</p>
              </div>
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              {(alert.reasons ?? []).map((reason) => (
                <span key={reason} className="rounded-full bg-muted/40 px-3 py-1 text-xs text-foreground/90">
                  {reason}
                </span>
              ))}
              {(alert.risk_categories ?? []).map((category) => (
                <span key={category} className="rounded-full bg-card/60 px-3 py-1 text-xs text-muted-foreground">
                  {category}
                </span>
              ))}
            </div>
          </article>
        ))}
        {alerts.length === 0 && (
          <div className="rounded-3xl border border-border/60 bg-card/40 p-5 text-sm text-muted-foreground">
            <div className="flex items-center gap-2">
              <Pulse className="h-4 w-4 text-foreground" />
              No alerts yet. Start the simulation to trigger the anomaly storyline.
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
