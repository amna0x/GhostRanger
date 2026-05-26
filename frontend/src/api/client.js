// API client — REST + WebSocket helpers.
//
// Dev: Vite proxies /api and /ws to the backend (default :8000, override
// VITE_BACKEND in vite.config). Empty BASE here = same-origin URLs, so
// the proxy handles routing and a backend port mismatch can't break ws.
//
// Prod: set VITE_API_URL to the absolute backend URL.
//
// Admin token: every privileged route (/api/admin/*, /api/users/*/lock,
// /ws/stream) requires Bearer auth. Set VITE_GHOSTRANGER_ADMIN_TOKEN in
// frontend/.env.local to the same value as the backend env var.
const RAW_BASE = import.meta.env.VITE_API_URL;
const BASE = (RAW_BASE === undefined || RAW_BASE === '' ? '' : RAW_BASE).replace(/\/$/, '');
const ADMIN_TOKEN = (import.meta.env.VITE_GHOSTRANGER_ADMIN_TOKEN || '').trim();
const WS_BASE = BASE
  ? BASE.replace(/^http/, 'ws')
  : `${typeof window !== 'undefined' && window.location.protocol === 'https:' ? 'wss' : 'ws'}://${typeof window !== 'undefined' ? window.location.host : 'localhost:5173'}`;

function authHeaders(extra) {
  const headers = { 'Content-Type': 'application/json', ...(extra || {}) };
  if (ADMIN_TOKEN) headers['Authorization'] = `Bearer ${ADMIN_TOKEN}`;
  return headers;
}

async function http(path, opts = {}) {
  const url = `${BASE}${path}`;
  let res;
  try {
    res = await fetch(url, {
      headers: authHeaders(opts.headers),
      ...opts,
    });
  } catch (networkErr) {
    const err = new Error(`Network error contacting ${url}: ${networkErr.message}`);
    err.kind = 'network';
    err.cause = networkErr;
    throw err;
  }
  if (!res.ok) {
    let payload = null;
    try { payload = await res.json(); }
    catch { try { payload = { detail: await res.text() }; } catch { /* ignore */ } }
    const err = new Error(`HTTP ${res.status}: ${payload?.detail ?? res.statusText}`);
    err.kind = 'http';
    err.status = res.status;
    err.payload = payload;
    throw err;
  }
  return res.json();
}

export function openStream(onMessage, onStatus) {
  const url = ADMIN_TOKEN
    ? `${WS_BASE}/ws/stream?token=${encodeURIComponent(ADMIN_TOKEN)}`
    : `${WS_BASE}/ws/stream`;
  let ws;
  let alive = true;
  let retry = 0;

  const connect = () => {
    ws = new WebSocket(url);
    ws.onopen = () => { retry = 0; onStatus?.('open'); };
    ws.onmessage = (event) => {
      try { onMessage(JSON.parse(event.data)); }
      catch { /* ignore */ }
    };
    ws.onclose = () => {
      onStatus?.('closed');
      if (!alive) return;
      retry = Math.min(retry + 1, 6);
      const delay = Math.min(800 * 2 ** retry, 8000);
      setTimeout(connect, delay);
    };
    ws.onerror = () => onStatus?.('error');
  };
  connect();
  return () => { alive = false; try { ws?.close(); } catch { /* ignore */ } };
}

export const api = {
  health: () => http('/api/health'),
  getDashboard: (focusUser) =>
    http(focusUser ? `/api/dashboard?focus_user=${encodeURIComponent(focusUser)}` : '/api/dashboard'),
  listUsers: () => http('/api/users'),
  getUser: (id) => http(`/api/users/${encodeURIComponent(id)}`),
  getAlerts: (limit = 20) => http(`/api/alerts?limit=${limit}`),
  getActivity: (limit = 30) => http(`/api/activity?limit=${limit}`),
  getMetrics: () => http('/api/metrics'),
  getDatasets: () => http('/api/datasets'),
  selectDataset: (dataset_id) =>
    http('/api/datasets/select', { method: 'POST', body: JSON.stringify({ dataset_id }) }),
  uploadDataset: ({ name, description = '', events }) =>
    http('/api/datasets/upload', { method: 'POST', body: JSON.stringify({ name, description, events }) }),
  loadActiveDataset: ({ limit = 500, reset_state = true } = {}) =>
    http(`/api/datasets/load-active?limit=${limit}&reset_state=${reset_state}`, { method: 'POST' }),
  setSystemMode: (mode) => http('/api/system/mode', { method: 'POST', body: JSON.stringify({ mode }) }),
  lockUser: (id) => http(`/api/users/${encodeURIComponent(id)}/lock`, { method: 'POST' }),
  unlockUser: (id) => http(`/api/users/${encodeURIComponent(id)}/unlock`, { method: 'POST' }),
  getFirewallEvents: (limit = 50) => http(`/api/monitoring/firewall?limit=${limit}`),
  getFileHistory: (limit = 50) => http(`/api/monitoring/files?limit=${limit}`),
  getTelemetry: () => http('/api/monitoring/telemetry'),
  getCorrelationChains: () => http('/api/correlation/chains'),
  listEndpoints: () => http('/api/endpoints'),
  getEndpoint: (deviceId) => http(`/api/endpoints/${encodeURIComponent(deviceId)}`),
  listIncidents: () => http('/api/incidents'),
  askAssistant: (message, context = {}) =>
    http('/api/assistant/chat', { method: 'POST', body: JSON.stringify({ message, context }) }),
  resetAssistant: () => http('/api/assistant/reset', { method: 'POST' }),
  assistantStatus: () => http('/api/assistant/status'),
  assistantReload: () => http('/api/assistant/reload', { method: 'POST' }),
  assistantProbe: () => http('/api/assistant/probe', { method: 'POST' }),
  getBreachIntel: () => http('/api/breach-intel'),
  resetBreachIntel: () => http('/api/breach-intel/reset', { method: 'POST' }),
  analyze: (event) => http('/api/analyze', { method: 'POST', body: JSON.stringify(event) }),
  analyzeBatch: (events) =>
    http('/api/analyze/batch', { method: 'POST', body: JSON.stringify({ events }) }),
  simulate: ({ anomaly = false, count = 1, severity = 'auto', user_id } = {}) => {
    const params = new URLSearchParams({ anomaly: String(anomaly), count: String(count), severity });
    if (user_id) params.set('user_id', user_id);
    return http(`/api/simulate?${params.toString()}`, { method: 'POST' });
  },
  startSimulation: (payload = {}) =>
    http('/api/simulation/start', {
      method: 'POST',
      body: JSON.stringify({
        duration_sec: 45,
        tick_ms: 850,
        start_pct: 0,
        end_pct: 0.58,
        reset_state: true,
        use_active_dataset: false,
        ...payload,
      }),
    }),
  stopSimulation: () => http('/api/simulation/stop', { method: 'POST' }),
  simulationStatus: () => http('/api/simulation/status'),
  getSessionSummary: () => http('/api/session/summary'),
  getSessionReport: () => http('/api/session/report'),
  getSessionReportDocx: async (theme = 'amber') => {
    const res = await fetch(`${BASE}/api/session/report.docx?theme=${encodeURIComponent(theme)}`, {
      headers: authHeaders(),
    });
    if (!res.ok) {
      const err = new Error(`HTTP ${res.status}: report download failed`);
      err.kind = 'http';
      err.status = res.status;
      throw err;
    }
    return res.blob();
  },
  assistantSelftest: () => http('/api/assistant/selftest', { method: 'POST' }),
  resetAll: () => http('/api/reset', { method: 'POST' }),

  // ---- SOC Admin actions (Windows-only for user ops) ----
  adminDisableUser: (username) =>
    http(`/api/admin/users/${encodeURIComponent(username)}/disable`, { method: 'POST' }),
  adminEnableUser: (username) =>
    http(`/api/admin/users/${encodeURIComponent(username)}/enable`, { method: 'POST' }),
  adminDeleteUser: (username) =>
    http(`/api/admin/users/${encodeURIComponent(username)}/delete`, { method: 'POST' }),
  adminKillProcess: (pid) =>
    http(`/api/admin/process/${encodeURIComponent(pid)}/kill`, { method: 'POST' }),
  adminAudit: () => http('/api/admin/audit'),
};
