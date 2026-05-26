import { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { gsap } from 'gsap';
import { useGSAP } from '@gsap/react';
import {
  Bot,
  RotateCcw,
  Send,
  Sparkles,
  Trash2,
  Wifi,
  WifiOff,
  X,
  Zap,
} from 'lucide-react';
import { Ghost } from './icons.jsx';
import { api } from '../api/client.js';

gsap.registerPlugin(useGSAP);

const ENTER_EASE = 'cubic-bezier(0.23, 1, 0.32, 1)';
const PANEL_DURATION = 0.22;

const SUGGESTED = {
  simple: [
    { icon: Sparkles, label: 'What happened in plain English?' },
    { icon: Zap, label: 'Why did the trust drop?' },
    { icon: Bot, label: 'Is the user dangerous?' },
    { icon: Send, label: 'What should I do next?' },
  ],
  pro: [
    { icon: Sparkles, label: 'Summarize the incident' },
    { icon: Zap, label: 'Explain latest critical alert' },
    { icon: Bot, label: 'Show correlated chains' },
    { icon: Send, label: 'Mitigation steps' },
  ],
};

export function AssistantAgent({ onAsk, context, onReset }) {
  const [open, setOpen] = useState(false);
  const [tone, setTone] = useState('simple');
  const [busy, setBusy] = useState(false);
  const [draft, setDraft] = useState('');
  const [history, setHistory] = useState([]);
  const [providerStatus, setProviderStatus] = useState(null);
  const [providerBusy, setProviderBusy] = useState(false);

  const fabRef = useRef(null);
  const panelRef = useRef(null);
  const scrollRef = useRef(null);
  const inputRef = useRef(null);
  const typingRef = useRef(null);
  const bubbleRefs = useRef(new Map());

  const stopTyping = () => {
    if (typingRef.current) {
      clearInterval(typingRef.current);
      typingRef.current = null;
    }
  };

  useEffect(() => () => stopTyping(), []);

  // Panel enter animation - origin bottom-right (anchored to FAB).
  useGSAP(
    () => {
      if (!open || !panelRef.current) return;
      const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      gsap.set(panelRef.current, { transformOrigin: '100% 100%' });
      if (reduce) {
        gsap.set(panelRef.current, { opacity: 1, scale: 1, y: 0 });
        return;
      }
      gsap.fromTo(
        panelRef.current,
        { opacity: 0, scale: 0.96, y: 8 },
        { opacity: 1, scale: 1, y: 0, duration: PANEL_DURATION, ease: ENTER_EASE },
      );
      inputRef.current?.focus();
    },
    { dependencies: [open], scope: panelRef },
  );

  // FAB subtle hover lift (hover-capable devices only).
  useGSAP(
    () => {
      const fab = fabRef.current;
      if (!fab) return;
      const mq = window.matchMedia('(hover: hover) and (pointer: fine)');
      if (!mq.matches) return;
      const enter = () => gsap.to(fab, { y: -3, duration: 0.18, ease: 'power2.out' });
      const leave = () => gsap.to(fab, { y: 0, duration: 0.22, ease: 'power2.out' });
      fab.addEventListener('pointerenter', enter);
      fab.addEventListener('pointerleave', leave);
      return () => {
        fab.removeEventListener('pointerenter', enter);
        fab.removeEventListener('pointerleave', leave);
      };
    },
    { scope: fabRef },
  );

  // Auto-scroll on history change.
  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [history, busy]);

  // Stagger new bubble entry.
  useGSAP(
    () => {
      if (!history.length) return;
      const last = history[history.length - 1];
      const node = bubbleRefs.current.get(last._key);
      if (!node) return;
      const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      if (reduce) {
        gsap.set(node, { opacity: 1, y: 0 });
        return;
      }
      gsap.fromTo(
        node,
        { opacity: 0, y: 6 },
        { opacity: 1, y: 0, duration: 0.18, ease: 'power2.out' },
      );
    },
    { dependencies: [history.length], scope: scrollRef },
  );

  // Provider status poll while panel open.
  useEffect(() => {
    if (!open) return;
    let cancelled = false;
    const tick = async () => {
      try {
        const s = await api.assistantStatus();
        if (!cancelled) setProviderStatus(s);
      } catch { /* ignore */ }
    };
    tick();
    const id = setInterval(tick, 8000);
    return () => { cancelled = true; clearInterval(id); };
  }, [open]);

  const pushMsg = (msg) => {
    setHistory((prev) => [...prev, { ...msg, _key: `${Date.now()}_${prev.length}` }]);
  };

  const ask = async (prompt) => {
    const message = prompt ?? draft;
    if (!message.trim() || busy) return;
    stopTyping();
    setBusy(true);
    pushMsg({ role: 'user', text: message });
    pushMsg({ role: 'assistant', text: '', typing: true });
    setDraft('');
    try {
      const res = await onAsk(message, { ...context, tone });
      const full = res.answer || 'No response.';
      stopTyping();
      let cursor = 0;
      const step = Math.max(1, Math.ceil(full.length / 240));
      typingRef.current = setInterval(() => {
        cursor = Math.min(full.length, cursor + step);
        const done = cursor >= full.length;
        setHistory((prev) => {
          const next = prev.slice();
          const last = next[next.length - 1];
          if (!last || last.role !== 'assistant') return prev;
          next[next.length - 1] = { ...last, text: full.slice(0, cursor), typing: !done };
          return next;
        });
        if (done) { stopTyping(); setBusy(false); }
      }, 16);
      try { setProviderStatus(await api.assistantStatus()); } catch { /* ignore */ }
    } catch (err) {
      stopTyping();
      setHistory((prev) => {
        const next = prev.slice();
        const last = next[next.length - 1];
        if (last) next[next.length - 1] = { ...last, text: err.message || 'Assistant unavailable.', typing: false };
        return next;
      });
      setBusy(false);
    }
  };

  const handleReset = async () => {
    stopTyping();
    setBusy(false);
    setHistory([]);
    try { await onReset?.(); } catch { /* ignore */ }
  };

  const handleReload = async () => {
    setProviderBusy(true);
    try {
      const s = await api.assistantReload();
      setProviderStatus(s);
    } catch { /* ignore */ }
    finally { setProviderBusy(false); }
  };

  const providerOk = providerStatus?.online;
  const providerName = providerStatus?.provider || 'offline';
  const providerModel = providerStatus?.model || '';
  const latency = providerStatus?.last_probe?.latency_ms;
  const statusError = providerStatus?.last_error;
  const isEmpty = history.length === 0;

  return (
    <>
      <button
        ref={fabRef}
        type="button"
        onClick={() => setOpen((v) => !v)}
        className={`gr-fab ${open ? 'gr-fab-open' : ''}`}
        aria-label={open ? 'Close assistant' : 'Open assistant'}
        title={open ? 'Close assistant' : 'Open assistant'}
      >
        <span className="gr-fab-pulse" aria-hidden />
        {open ? <X className="h-5 w-5" /> : <Ghost className="h-6 w-6" />}
        {providerOk && !open && <span className="gr-fab-dot" aria-hidden />}
      </button>

      <AnimatePresence>
        {open && (
        <motion.aside
          ref={panelRef}
          className="gr-panel"
          role="dialog"
          aria-label="GhostRanger assistant"
          initial={{ opacity: 0, y: 24, scale: 0.96 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: 24, scale: 0.96, transition: { duration: 0.18, ease: [0.4, 0, 1, 1] } }}
          transition={{ type: 'spring', stiffness: 420, damping: 34, mass: 0.7 }}
          style={{ transformOrigin: 'bottom right' }}
        >
          <header className="gr-head">
            <div className="gr-head-left">
              <div className="gr-avatar">
                <Ghost className="h-5 w-5" />
              </div>
              <div className="gr-head-text">
                <h3 className="gr-title">GhostRanger Assistant</h3>
                <p className="gr-sub">
                  <span className={`gr-status-dot ${providerOk ? 'is-on' : 'is-off'}`} />
                  {providerOk
                    ? `${providerName} · ${providerModel}${latency ? ` · ${latency}ms` : ''}`
                    : 'offline · static replies'}
                </p>
              </div>
            </div>
            <div className="gr-head-actions">
              <button
                type="button"
                className="gr-icon-btn"
                onClick={handleReload}
                disabled={providerBusy}
                aria-label="Reload provider"
                title="Reload provider"
              >
                <RotateCcw className="h-4 w-4" />
              </button>
              <button
                type="button"
                className="gr-icon-btn"
                onClick={handleReset}
                disabled={isEmpty}
                aria-label="Clear chat"
                title="Clear chat"
              >
                <Trash2 className="h-4 w-4" />
              </button>
              <button
                type="button"
                className="gr-icon-btn"
                onClick={() => setOpen(false)}
                aria-label="Close"
                title="Close"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </header>

          <div className="gr-tone">
            <button
              type="button"
              onClick={() => setTone('simple')}
              className={`gr-tone-btn ${tone === 'simple' ? 'is-active' : ''}`}
              aria-pressed={tone === 'simple'}
            >
              Simple
            </button>
            <button
              type="button"
              onClick={() => setTone('pro')}
              className={`gr-tone-btn ${tone === 'pro' ? 'is-active' : ''}`}
              aria-pressed={tone === 'pro'}
            >
              SOC Analyst
            </button>
            <span className={`gr-tone-thumb ${tone === 'pro' ? 'is-right' : ''}`} aria-hidden />
          </div>

          {statusError && (
            <div className="gr-banner">
              {providerOk ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
              <span className="truncate">{statusError}</span>
            </div>
          )}

          <div ref={scrollRef} className="gr-scroll">
            {isEmpty ? (
              <div className="gr-empty">
                <div className="gr-empty-mark" aria-hidden>
                  <Ghost className="h-7 w-7" />
                </div>
                <h4 className="gr-empty-title">Ask the Ranger</h4>
                <p className="gr-empty-sub">
                  Live answers about trust drops, alerts, telemetry, and what to do next.
                </p>
                <div className="gr-empty-grid">
                  {SUGGESTED[tone].map(({ icon: Icon, label }) => (
                    <button
                      key={label}
                      type="button"
                      onClick={() => ask(label)}
                      disabled={busy}
                      className="gr-suggest"
                    >
                      <Icon className="h-3.5 w-3.5" />
                      <span>{label}</span>
                    </button>
                  ))}
                </div>
              </div>
            ) : (
              history.map((msg) => (
                <div
                  key={msg._key}
                  ref={(el) => {
                    if (el) bubbleRefs.current.set(msg._key, el);
                    else bubbleRefs.current.delete(msg._key);
                  }}
                  className={`gr-row gr-row-${msg.role}`}
                >
                  {msg.role === 'assistant' && (
                    <div className="gr-bubble-avatar" aria-hidden>
                      <Ghost className="h-3.5 w-3.5" />
                    </div>
                  )}
                  <div className={`gr-bubble gr-bubble-${msg.role}`}>
                    {msg.typing && !msg.text ? (
                      <span className="gr-typing" aria-label="Assistant is typing">
                        <span /><span /><span />
                      </span>
                    ) : (
                      <>
                        {msg.text}
                        {msg.typing && msg.text && <span className="gr-caret">|</span>}
                      </>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>

          <form
            className="gr-input"
            onSubmit={(e) => { e.preventDefault(); ask(); }}
          >
            <input
              ref={inputRef}
              type="text"
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder={tone === 'simple' ? 'Ask in plain English…' : 'Ask the SOC analyst…'}
              disabled={busy}
              className="gr-input-field"
              aria-label="Message"
            />
            <button
              type="submit"
              disabled={busy || !draft.trim()}
              className="gr-send"
              aria-label="Send"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </motion.aside>
        )}
      </AnimatePresence>
    </>
  );
}
