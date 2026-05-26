// Tiny, dependency-free SVG sparkline. Avoids pulling Recharts into admin.

export function TrustHistoryGraph({ history = [], height = 110 }) {
  if (!history || history.length < 2) {
    return (
      <div className="grid h-[110px] place-items-center rounded-lg border border-border/60 bg-background/70 text-xs text-muted-foreground">
        Not enough trust history yet.
      </div>
    );
  }
  const points = history.map((h, i) => ({
    x: i,
    y: typeof h.trust_score === 'number' ? h.trust_score : 100,
  }));
  const w = 320;
  const padX = 6;
  const padY = 8;
  const maxX = Math.max(1, points.length - 1);
  const minY = 0;
  const maxY = 100;
  const xFor = (i) => padX + (i / maxX) * (w - padX * 2);
  const yFor = (v) => height - padY - ((v - minY) / (maxY - minY)) * (height - padY * 2);
  const path = points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${xFor(p.x).toFixed(1)} ${yFor(p.y).toFixed(1)}`).join(' ');
  const last = points[points.length - 1];
  const tone = last.y > 90 ? '#34d399' : last.y > 60 ? '#fbbf24' : '#fb7185';
  // Band lines mark the new thresholds: 60 (critical floor) and 90 (suspicious floor).
  const bandLow = yFor(60);
  const bandMid = yFor(90);
  return (
    <svg viewBox={`0 0 ${w} ${height}`} className="h-[110px] w-full">
      <defs>
        <linearGradient id="trustFill" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor={tone} stopOpacity="0.32" />
          <stop offset="100%" stopColor={tone} stopOpacity="0" />
        </linearGradient>
      </defs>
      <line x1={padX} x2={w - padX} y1={bandMid} y2={bandMid} stroke="rgba(52,211,153,0.18)" strokeDasharray="3 3" />
      <line x1={padX} x2={w - padX} y1={bandLow} y2={bandLow} stroke="rgba(251,113,133,0.22)" strokeDasharray="3 3" />
      <path
        d={`${path} L ${xFor(maxX).toFixed(1)} ${(height - padY).toFixed(1)} L ${padX} ${(height - padY).toFixed(1)} Z`}
        fill="url(#trustFill)"
      />
      <path d={path} stroke={tone} strokeWidth="2" fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx={xFor(last.x)} cy={yFor(last.y)} r="3" fill={tone} />
    </svg>
  );
}
