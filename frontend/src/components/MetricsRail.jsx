import { Clock, Radar, Stack, TrendDown } from './icons.jsx';

export function MetricsRail({ metrics }) {
  const cards = [
    {
      label: 'Login Time Deviation',
      value: `${metrics?.login_time_deviation ?? 0}h`,
      caption: 'Average drift outside standard work hours',
      icon: <Clock className="h-4 w-4" />,
    },
    {
      label: 'Action Frequency',
      value: `${metrics?.action_frequency ?? 0}`,
      caption: 'Average events per active identity',
      icon: <Stack className="h-4 w-4" />,
    },
    {
      label: 'Session Irregularity',
      value: `${metrics?.session_irregularity ?? 0}%`,
      caption: 'Short or abnormally long sessions',
      icon: <TrendDown className="h-4 w-4" />,
    },
    {
      label: 'Anomaly Rate',
      value: `${metrics?.anomaly_rate ?? 0}%`,
      caption: 'Isolation Forest suspicious events',
      icon: <Radar className="h-4 w-4" />,
    },
  ];

  return (
    <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      {cards.map((card) => (
        <div key={card.label} className="panel-tight">
          <div className="flex items-center gap-2 text-[11px] uppercase tracking-[0.28em] text-muted-foreground">
            <span className="text-foreground">{card.icon}</span>
            {card.label}
          </div>
          <div className="mt-3 font-display text-3xl text-foreground">{card.value}</div>
          <p className="mt-2 text-sm text-muted-foreground">{card.caption}</p>
        </div>
      ))}
    </section>
  );
}
