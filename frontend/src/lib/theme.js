// Centralized semantic color tokens. All status / tone styling derives from here.
// Components should not hardcode emerald/amber/rose. Import these maps instead.

import { TRUST_BANDS } from './severity.js';

// Severity tones use the standard SOC palette: green = normal, amber = watch,
// rose = danger. The brand orange (`--primary`) is reserved for chrome only —
// trust ring, primary button, focus rings — never for severity badges.
export const TONE_BG = {
  safe:   'border-emerald-500/30 bg-emerald-500/10',
  info:   'border-primary/25 bg-primary/10',
  watch:  'border-amber-500/30 bg-amber-500/10',
  danger: 'border-destructive/40 bg-destructive/10',
};

export const TONE_TEXT = {
  safe:   'text-emerald-600 dark:text-emerald-300',
  info:   'text-primary',
  watch:  'text-amber-600 dark:text-amber-300',
  danger: 'text-destructive',
};

export const TONE_BADGE = {
  safe:   'bg-emerald-500/15 text-emerald-700 dark:text-emerald-200 border-emerald-500/30',
  info:   'bg-primary/15 text-primary border-primary/30',
  watch:  'bg-amber-500/15 text-amber-700 dark:text-amber-200 border-amber-500/30',
  danger: 'bg-destructive/15 text-destructive border-destructive/40',
};

export const TONE_DOT = {
  safe:   'bg-emerald-400 shadow-[0_0_10px_rgba(52,211,153,0.6)]',
  info:   'bg-primary shadow-[0_0_10px_hsl(var(--primary)/0.6)]',
  watch:  'bg-amber-400 shadow-[0_0_10px_rgba(245,158,11,0.65)]',
  danger: 'bg-destructive shadow-[0_0_10px_hsl(var(--destructive)/0.65)]',
};

// Status -> tone (canonical short labels from severity.js)
export const STATUS_TONE = {
  Normal: 'safe',
  Suspicious: 'watch',
  'CRITICAL THREAT': 'danger',
  Locked: 'danger',
  'Awaiting activity': 'safe',
};

// Band key -> tone
export const BAND_TONE = TRUST_BANDS.reduce((acc, band) => {
  acc[band.key] = band.tone;
  return acc;
}, {});

export function toneForStatus(status) {
  return STATUS_TONE[status] || 'info';
}

// Trust ring color picker (used by the gauge)
export function colorForTrust(trust) {
  for (const band of TRUST_BANDS) {
    if (trust >= band.minimum && trust <= band.maximum) return band.color;
  }
  return TRUST_BANDS[TRUST_BANDS.length - 1].color;
}
