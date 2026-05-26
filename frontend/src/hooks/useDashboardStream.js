import { useCallback, useEffect, useRef, useState } from 'react';
import { openStream } from '../api/client.js';

// Single source of truth: WebSocket-driven snapshot. Falls back to onPoll handler
// (callable that returns a fresh snapshot) every `pollMs` while WS not connected.
export function useDashboardStream({ pollFetch, pollMs = 2000 }) {
  const [snapshot, setSnapshot] = useState(null);
  const [wsState, setWsState] = useState('connecting');
  const [error, setError] = useState(null);
  const [lastEvent, setLastEvent] = useState(null);
  const [chain, setChain] = useState(null);
  const pollFetchRef = useRef(pollFetch);
  const wsOpenRef = useRef(false);
  const knownUsersRef = useRef(new Set());
  pollFetchRef.current = pollFetch;

  const commitSnapshot = useCallback((data) => {
    if (data && Array.isArray(data.users)) {
      knownUsersRef.current = new Set(
        data.users.map((u) => u && u.user_id).filter(Boolean),
      );
    }
    setSnapshot(data);
  }, []);

  useEffect(() => {
    let cancelled = false;
    let pollTimer;

    const schedulePoll = (delayMs) => {
      if (cancelled) return;
      pollTimer = window.setTimeout(poll, delayMs);
    };

    const poll = async () => {
      if (cancelled) return;
      const wsOpen = wsOpenRef.current;
      try {
        const data = await pollFetchRef.current();
        if (!cancelled) {
          if (wsOpen) {
            // WS owns the live stream; don't clobber merged activity. Only
            // reconcile the principal roster so a newly added OS account
            // shows up in the SOC list + user dropdown without a reload.
            if (data && Array.isArray(data.users)) {
              knownUsersRef.current = new Set(
                data.users.map((u) => u && u.user_id).filter(Boolean),
              );
              setSnapshot((prev) =>
                prev ? { ...prev, users: data.users } : data,
              );
            }
          } else {
            commitSnapshot(data);
          }
          setError(null);
        }
      } catch (err) {
        if (!cancelled) setError(err);
      }
      if (!cancelled) {
        schedulePoll(wsOpen ? Math.min(Math.max(pollMs, 1000) * 3, 15000) : pollMs);
      }
    };
    poll();

    const close = openStream(
      (msg) => {
        if (msg.type === 'snapshot' && msg.snapshot) {
          commitSnapshot(msg.snapshot);
        } else if (msg.type === 'event' && msg.event) {
          setLastEvent(msg.event);
          const uid = msg.event.user_id;
          if (uid && !knownUsersRef.current.has(uid)) {
            // New principal (e.g. a freshly added OS account) arrives as an
            // event, not a fresh snapshot. Pull one full snapshot so the SOC
            // roster + user dropdown pick it up immediately instead of after
            // the next WS reconnect.
            knownUsersRef.current.add(uid);
            pollFetchRef.current()
              .then((data) => { if (!cancelled) commitSnapshot(data); })
              .catch(() => { /* keep merged state; next poll/reconnect retries */ });
          }
          setSnapshot((prev) => {
            if (!prev) return prev;
            const activity = [msg.event, ...(prev.activity || [])].slice(0, 60);
            const alerts = msg.event.status !== 'Normal'
              ? [msg.event, ...(prev.alerts || [])].slice(0, 30)
              : (prev.alerts || []);
            const trust = prev.trust && prev.trust.focus_user === msg.event.user_id
              ? { ...prev.trust, trust_score: msg.event.trust_score, status: msg.event.status }
              : prev.trust;
            return { ...prev, activity, alerts, trust };
          });
        } else if (msg.type === 'attack_chain') {
          setChain(msg.chain);
        } else if (msg.type === 'reset') {
          setSnapshot(null);
          setLastEvent(null);
          setChain(null);
        }
      },
      (status) => {
        wsOpenRef.current = status === 'open';
        setWsState(status);
      },
    );

    return () => {
      cancelled = true;
      if (pollTimer) clearTimeout(pollTimer);
      close();
    };
  }, [pollMs]);

  const refetch = useCallback(async () => {
    try {
      const data = await pollFetchRef.current();
      commitSnapshot(data);
      setError(null);
      return data;
    } catch (err) {
      setError(err);
      return null;
    }
  }, []);

  return { snapshot, wsState, error, lastEvent, chain, refetch, applySnapshot: setSnapshot };
}
