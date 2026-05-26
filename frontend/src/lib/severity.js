// Mirror of backend/core/severity.py.
//
// Trust band rules (mirror backend/core/severity.py):
//   trust >= 75      -> Normal
//   40 <= trust < 75 -> Suspicious
//   trust <  40      -> Critical Threat

export const TRUST_BANDS = [
  {
    key: 'normal',
    label: 'Normal',
    short: 'Normal',
    minimum: 75,
    maximum: 100,
    color: '#34d399',
    tone: 'safe',
    description: 'Behavior aligned with learned baseline. Trust >= 75.',
    posture: 'Posture is healthy.',
    rating: 'LOW',
  },
  {
    key: 'suspicious',
    label: 'Suspicious',
    short: 'Suspicious',
    minimum: 40,
    maximum: 74.99,
    color: '#f59e0b',
    tone: 'watch',
    description: 'Trust drifted to 40-75. Analyst review recommended.',
    posture: 'Behavior drift detected.',
    rating: 'MEDIUM',
  },
  {
    key: 'critical',
    label: 'Critical Threat',
    short: 'CRITICAL THREAT',
    minimum: 0,
    maximum: 39.99,
    color: '#fb7185',
    tone: 'danger',
    description: 'Trust collapsed below 40. Containment required.',
    posture: 'Containment required.',
    rating: 'HIGH',
  },
];

export const SEVERITY_RANK = { low: 0, medium: 1, high: 2, critical: 3 };
const BAND_RANK = { normal: 0, suspicious: 1, critical: 2 };

export function bandFor(trust) {
  if (typeof trust !== 'number' || Number.isNaN(trust)) return TRUST_BANDS[0];
  for (const band of TRUST_BANDS) {
    if (trust >= band.minimum && trust <= band.maximum) return band;
  }
  return TRUST_BANDS[TRUST_BANDS.length - 1];
}

export function statusLabel(trust) {
  return bandFor(trust).short;
}

export function severityRank(sev) {
  return SEVERITY_RANK[(sev || 'low').toLowerCase()] ?? 0;
}

export function resolveStatus({ trust = 100, findings = [], hasCriticalChain = false } = {}) {
  const baseBand = bandFor(trust);
  const worst = findings.reduce((m, f) => Math.max(m, severityRank(f.severity)), 0);

  let forced;
  if (hasCriticalChain || worst >= SEVERITY_RANK.critical) {
    forced = TRUST_BANDS[2];
  } else if (worst >= SEVERITY_RANK.medium && baseBand.key === 'normal') {
    forced = TRUST_BANDS[1];
  } else {
    forced = baseBand;
  }

  const final = (BAND_RANK[forced.key] >= BAND_RANK[baseBand.key]) ? forced : baseBand;

  return {
    status: final.short,
    label: final.label,
    key: final.key,
    color: final.color,
    tone: final.tone,
    description: final.description,
    posture: final.posture,
    rating: final.rating,
    trust,
    trust_band: baseBand.key,
  };
}

export const STATUS_TO_KEY = {
  Normal: 'normal',
  Suspicious: 'suspicious',
  'CRITICAL THREAT': 'critical',
  Locked: 'critical',
  'Awaiting activity': 'normal',
};

export function keyFromStatus(status) {
  return STATUS_TO_KEY[status] || 'normal';
}
