import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { Activity } from './icons.jsx';

export function TimelinePanel({ history }) {
  const data = history.map((item, index) => ({
    step: index + 1,
    trust: item.trust_score,
    status: item.status,
  }));

  return (
    <section className="panel">
      <div className="mb-4 flex items-center justify-between gap-3">
        <div>
          <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">Behavior Timeline</p>
          <h2 className="mt-2 font-display text-3xl text-foreground">Trust trajectory</h2>
        </div>
        <div className="flex items-center gap-2 rounded-full border border-border/60 bg-card/50 px-3 py-2 text-xs text-muted-foreground">
          <Activity className="h-4 w-4 text-foreground" />
          {data.length} scored events
        </div>
      </div>
      <div className="h-[340px]">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 20, right: 10, left: -20, bottom: 0 }}>
            <defs>
              <linearGradient id="trustFill" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor="hsl(var(--chart-trust))" stopOpacity={0.26} />
                <stop offset="100%" stopColor="hsl(var(--chart-trust))" stopOpacity={0.04} />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="hsl(var(--border) / 0.6)" vertical={false} />
            <XAxis
              dataKey="step"
              tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 11 }}
              axisLine={false}
              tickLine={false}
            />
            <YAxis
              domain={[0, 100]}
              tick={{ fill: 'hsl(var(--muted-foreground))', fontSize: 11 }}
              axisLine={false}
              tickLine={false}
            />
            <Tooltip
              contentStyle={{
                background: 'hsl(var(--background) / 0.92)',
                border: '1px solid hsl(var(--border) / 0.7)',
                borderRadius: '18px',
                color: 'hsl(var(--foreground))',
              }}
            />
            <ReferenceLine y={70} stroke="hsl(var(--border) / 0.9)" strokeDasharray="4 4" />
            <ReferenceLine y={30} stroke="hsl(var(--border) / 0.9)" strokeDasharray="4 4" />
            <Area type="monotone" dataKey="trust" stroke="none" fill="url(#trustFill)" />
            <Line
              type="monotone"
              dataKey="trust"
              stroke="hsl(var(--chart-trust))"
              strokeWidth={3}
              dot={false}
              isAnimationActive={false}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </section>
  );
}
