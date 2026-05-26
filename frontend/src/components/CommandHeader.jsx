import { motion } from 'framer-motion';
import { Ghost, Pulse, Radar, Stack } from './icons.jsx';
import { ThemeSwitch } from '@/components/ui/theme-switch-button';
import { Shield } from 'lucide-react';

export function CommandHeader({ healthy, simulation, onLogout, scrolled = false, mode = 'Demo Mode', dataset = null }) {
  const datasetId = dataset?.id || dataset?.name;
  const isLive = mode === 'Live Monitoring Mode' || mode === 'Real-Time Analysis';
  const isUploaded = !!datasetId && !['demo_7_users', 'enterprise_7_users', 'enterprise_10_users'].includes(datasetId);
  const source = isLive
    ? 'Live telemetry'
    : isUploaded
      ? 'Uploaded dataset'
      : simulation?.running
        ? 'Synthetic simulation'
        : 'Synthetic dataset';
    const modeLabel = isLive || mode === 'Enterprise Mode' || isUploaded ? 'Enterprise Mode' : 'Demo Mode';

  return (
    <motion.header
      initial={{ y: -72, opacity: 0 }}
      animate={{ y: 0, opacity: 1 }}
      transition={{ type: 'spring', stiffness: 320, damping: 30, mass: 0.8 }}
      className={`fixed inset-x-0 top-0 z-40 border-b border-border/60 bg-background/85 backdrop-blur-xl transition-[padding,box-shadow,background-color] duration-300 ease-out ${scrolled ? 'shadow-[0_8px_24px_-12px_hsl(220_20%_2%/0.6)] bg-background/92' : ''}`}
      data-scrolled={scrolled || undefined}
    >
      <div className={`mx-auto flex w-full flex-col gap-3 px-4 transition-[padding,gap] duration-300 ease-out lg:flex-row lg:items-center lg:justify-between lg:px-6 ${scrolled ? 'py-2 lg:gap-3' : 'py-4 lg:gap-4'}`}>
        <div className="flex min-w-0 items-center gap-3 sm:gap-4">
          <div className={`grid shrink-0 place-items-center rounded-2xl border border-border/60 bg-card/70 gr-logo transition-[width,height] duration-300 ease-out ${scrolled ? 'h-9 w-9' : 'h-10 w-10 sm:h-12 sm:w-12'}`}>
            <Ghost className={`text-foreground transition-[width,height] duration-300 ease-out ${scrolled ? 'h-5 w-5' : 'h-6 w-6'}`} />
          </div>
          <div className="min-w-0">
            <p className={`uppercase tracking-[0.32em] text-muted-foreground transition-[font-size,opacity] duration-300 ease-out ${scrolled ? 'text-[9px] opacity-70' : 'text-[10px] opacity-100'}`}>GhostRanger</p>
            <h1 className={`font-display tracking-[0.08em] text-foreground transition-[font-size] duration-300 ease-out ${scrolled ? 'text-base' : 'text-xl sm:text-2xl'}`}>
              Insider threat command deck
            </h1>
          </div>
        </div>
        <div className="flex w-full flex-wrap items-center gap-2 text-xs lg:w-auto lg:justify-end">
          <ModeBadge mode={mode} modeLabel={modeLabel} source={source} datasetId={datasetId} />
          <StatusIcon
            icon={<Shield className="h-4 w-4" />}
            tone={healthy ? 'ok' : 'bad'}
            label={healthy ? 'Detection engine online' : 'Backend offline'}
          />
          <StatusIcon
            icon={<Radar className="h-4 w-4" />}
            tone={simulation?.running ? 'ok' : 'neutral'}
            label={simulation?.running ? `Simulation ${simulation.phase}` : 'Simulation idle'}
          />
          <ThemeSwitch className="h-10 w-10" />
        </div>
      </div>
    </motion.header>
  );
}

function ModeBadge({ mode, modeLabel, source, datasetId }) {
  const title = datasetId ? `${mode} - ${source}: ${datasetId}` : `${mode} - ${source}`;
  const icon = modeLabel === 'Enterprise Mode'
    ? <Radar className="h-4 w-4" />
    : mode === 'Live Monitoring Mode' || mode === 'Real-Time Analysis'
    ? <Pulse className="h-4 w-4" />
      : <Ghost className="h-4 w-4" />;

  return (
    <div
      className="flex h-10 items-center gap-2 rounded-full border border-border/60 bg-card/70 px-3 text-foreground shadow-sm"
      title={title}
      aria-label={title}
    >
      <span className="text-primary">{icon}</span>
      <span className="text-[10px] uppercase tracking-[0.18em] text-muted-foreground">{modeLabel}</span>
    </div>
  );
}

function StatusIcon({ icon, tone, label }) {
  const toneStyle = {
    ok: {
      borderColor: 'hsl(160 60% 38% / 0.45)',
      background: 'hsl(160 60% 42% / 0.14)',
      color: 'hsl(160 70% 26%)',
    },
    bad: {
      borderColor: 'hsl(var(--destructive) / 0.55)',
      background: 'hsl(var(--destructive) / 0.14)',
      color: 'hsl(var(--destructive))',
    },
    neutral: {
      borderColor: 'hsl(var(--border) / 0.7)',
      background: 'hsl(var(--card) / 0.7)',
      color: 'hsl(var(--muted-foreground))',
    },
  }[tone];

  return (
    <div
      className="hidden h-10 w-10 items-center justify-center rounded-full border text-[11px] uppercase tracking-[0.16em] dark:text-foreground md:inline-flex"
      style={toneStyle}
      title={label}
      aria-label={label}
      role="img"
    >
      {icon}
    </div>
  );
}
