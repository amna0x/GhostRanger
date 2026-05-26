// Lightweight parent->child process tree built from a stream of events
// that have metadata.parent_pid + metadata.pid. Renders as nested list.

import { useState } from 'react';
import { api } from '../../../api/client.js';

export function ProcTree({ events = [] }) {
  const nodes = new Map(); // pid -> { pid, image, cmdline, ts, parent_pid, children: [] }
  for (const e of events) {
    const m = e.metadata || {};
    const pid = m.pid;
    if (pid === undefined || pid === null) continue;
    if (!nodes.has(pid)) {
      nodes.set(pid, {
        pid,
        ppid: m.parent_pid,
        image: m.process_image || m.parent_name || e.feature_vector?.action_type,
        cmdline: m.cmdline || m.command,
        ts: e.timestamp,
        status: e.status,
        children: [],
      });
    }
  }
  // wire children
  for (const node of nodes.values()) {
    if (node.ppid && nodes.has(node.ppid)) {
      nodes.get(node.ppid).children.push(node);
    }
  }
  const roots = [];
  for (const node of nodes.values()) {
    if (!node.ppid || !nodes.has(node.ppid)) roots.push(node);
  }
  if (!roots.length) {
    return (
      <div className="rounded-lg border border-border/60 bg-background/70 p-4 text-sm text-muted-foreground">
        No process ancestry captured yet. Enable Sysmon or 4688 with cmdline for a richer tree.
      </div>
    );
  }
  return (
    <ul className="space-y-1 text-xs">
      {roots.slice(0, 20).map((n) => <ProcNode key={`${n.pid}-${n.ts}`} node={n} depth={0} />)}
    </ul>
  );
}

function ProcNode({ node, depth }) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null);
  const tone = node.status === 'CRITICAL THREAT'
    ? 'border-destructive/40 bg-destructive/10 text-destructive dark:text-rose-100'
    : node.status === 'Suspicious'
    ? 'border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-100'
    : 'border-border/60 bg-card/40 text-foreground/85';
  const killable = typeof node.pid === 'number' && node.pid > 0;
  const onKill = async (e) => {
    e.stopPropagation();
    if (!killable || busy) return;
    if (!window.confirm(`Kill pid ${node.pid} (${node.image || 'unknown'})? This is irreversible.`)) return;
    setBusy(true);
    try {
      await api.adminKillProcess(node.pid);
      setResult({ ok: true, text: 'killed' });
    } catch (err) {
      setResult({ ok: false, text: err?.payload?.detail || err.message || 'kill failed' });
    } finally {
      setBusy(false);
    }
  };
  return (
    <li className={`rounded-md border ${tone} p-2`} style={{ marginLeft: depth * 14 }}>
      <div className="flex items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate font-mono text-[12px] text-foreground">{node.image || '(unknown)'}</p>
          {node.cmdline && (
            <p className="truncate font-mono text-[11px] text-muted-foreground">{node.cmdline}</p>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-2 text-right">
          <div>
            <p className="text-[10px] uppercase tracking-[0.18em] text-muted-foreground">pid {node.pid ?? '?'}</p>
            {node.ppid && <p className="text-[10px] text-muted-foreground">ppid {node.ppid}</p>}
          </div>
          {killable && (
            <button
              type="button"
              onClick={onKill}
              disabled={busy || result?.ok}
              title={result?.ok ? 'process killed' : `terminate pid ${node.pid}`}
              className={`rounded-md border px-2 py-1 text-[10px] font-semibold uppercase tracking-[0.12em] transition ${
                result?.ok
                  ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-700 dark:text-emerald-200'
                  : result?.ok === false
                    ? 'border-destructive/50 bg-destructive/15 text-destructive'
                    : 'border-destructive/50 bg-destructive/10 text-destructive hover:bg-destructive/20'
              } disabled:opacity-50`}
            >
              {busy ? '…' : result?.ok ? 'killed' : 'kill'}
            </button>
          )}
        </div>
      </div>
      {result?.text && !result.ok && (
        <p className="mt-1 text-[10px] text-destructive">{result.text}</p>
      )}
      {node.children.length > 0 && (
        <ul className="mt-1 space-y-1">
          {node.children.slice(0, 12).map((c) => <ProcNode key={`${c.pid}-${c.ts}`} node={c} depth={depth + 1} />)}
        </ul>
      )}
    </li>
  );
}
