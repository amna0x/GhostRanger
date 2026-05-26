import { useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';

const SECTIONS = [
  {
    title: 'What is a Ghost User?',
    body: 'A "Ghost User" is a synthetic insider identity GhostRanger tracks across the demo. Each ghost user (ghost_01 … ghost_10) has a normal behavior baseline (login hours, action mix, session length, sensitive-file touches). The detector compares every new event against that baseline. Deviation = trust drop. The label "ghost" simply means the identity is generated, not pulled from your real directory — the math is the same one a SOC would run against a real employee.',
  },
  {
    title: 'How to use this dashboard',
    body: 'Pick a mode at the top: Demo Mode (canned story), Enterprise Mode (upload your own JSON event logs), or Real-Time Analysis (Windows endpoint telemetry). Demo + Enterprise: hit Start, watch trust degrade, alerts populate, risk tiles light up. Stop when you want to inspect. Reset clears everything. Restart wipes + replays. After a run completes, the Download Report button appears in the upload panel.',
  },
  {
    title: 'Trust Score (the big circle)',
    body: 'Number from 0 to 100. Starts high (safe) and drops as the AI sees behavior that does not match the user\'s normal pattern. Trust > 60 = Normal. 55 < trust <= 60 = Suspicious. Trust <= 55 = Critical Threat. Once a user hits Critical, auto-recovery is locked — only an operator unlock or full reset can pull them back into Normal.',
  },
  {
    title: 'Monitored Identity',
    body: 'The user the dashboard is currently focused on. By default ghost_01. Click any user in the User Matrix to switch focus.',
  },
  {
    title: 'Simulation Engine',
    body: 'Drives the live demo. Start = begin streaming events. Stop = pause. Restart = stop + wipe history + start fresh. Reset = stop + wipe everything (back to a clean dashboard). Tick rate is how often a new event is generated. Anomaly Ramp shows the current probability of injecting a malicious event.',
  },
  {
    title: 'Live Event Terminal',
    body: 'CLI-style stream of every event as it happens. Bright row = Critical Threat. Mid-tone = Suspicious. Dim tone = Normal. Newest event flashes at the top.',
  },
  {
    title: 'Behavioral Metrics Rail',
    body: 'Aggregate signals across the running window. Login Time Deviation = how far logins are from work hours. Action Frequency = events per active user. Session Irregularity = % of sessions that were unusually short or long. Anomaly Rate = % of events flagged as not Normal.',
  },
  {
    title: 'Trust Trend Timeline',
    body: 'Per-user trust score history. Watch it slope downward as anomalies inject. Each point is a scored event.',
  },
  {
    title: 'Risk Board (six tiles)',
    body: 'The breach intelligence panel. Six categories of risk: Credential Abuse, Insider Threat, Data Exfiltration, Behavioral Anomaly, Unusual Access Pattern, Privilege Misuse. A tile brightens (Hot) when a recent event matched that category. Tiles cool back to Standby after 25 seconds without new evidence.',
  },
  {
    title: 'User Matrix',
    body: 'All monitored users + their current trust + last status. Click a user to focus the rest of the dashboard on them. The simulator biases anomalies toward ghost_01 so the trust drop has a clear story.',
  },
  {
    title: 'Detection Queue (Alerts)',
    body: 'Only Suspicious + Critical events. Each alert shows the user, current trust, and the reasoning chips ("off-hours activity", "download of sensitive file") explaining WHY the AI flagged it. The reasoning chips are interpretability — judges should see this is not a black box.',
  },
  {
    title: 'Live Activity Feed',
    body: 'Same stream as the terminal but in card form, with detailed context per event: IP, resource sensitivity score, session length, and risk categories triggered.',
  },
];

export function HelpPanel({ open: controlledOpen, onOpenChange }) {
  const [internalOpen, setInternalOpen] = useState(false);
  const isControlled = typeof controlledOpen === 'boolean';
  const open = isControlled ? controlledOpen : internalOpen;
  const setOpen = (next) => {
    if (!isControlled) setInternalOpen(next);
    onOpenChange?.(next);
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="fixed bottom-6 right-6 z-30 grid h-12 w-12 place-items-center rounded-full border border-border/60 bg-card/60 text-foreground shadow-neon transition hover:bg-card/80"
        title="Dashboard guide"
        aria-label="Open dashboard guide"
      >
        ?
      </button>

      <AnimatePresence>
      {open && (
        <motion.div
          className="fixed inset-0 z-40 flex items-end justify-center bg-background/85 backdrop-blur-sm p-4 md:items-center"
          onClick={() => setOpen(false)}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
        >
          <motion.div
            className="relative w-full max-w-3xl max-h-[85vh] overflow-y-auto rounded-3xl border border-border/60 bg-background p-6 text-foreground"
            onClick={(e) => e.stopPropagation()}
            initial={{ opacity: 0, y: 28, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 28, scale: 0.97, transition: { duration: 0.18, ease: [0.4, 0, 1, 1] } }}
            transition={{ type: 'spring', stiffness: 380, damping: 32, mass: 0.7 }}
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">Dashboard Guide</p>
                <h2 className="mt-2 font-display text-3xl text-foreground">What every panel means</h2>
                <p className="mt-2 text-sm text-muted-foreground">
                  Quick walkthrough of each section. Use Start to inject a demo storyline, then watch trust degrade and tiles light up.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded-full border border-border/60 bg-card/50 px-3 py-1 text-sm text-muted-foreground hover:bg-card/70 hover:text-foreground"
              >
                Close
              </button>
            </div>

            <ol className="mt-5 space-y-4">
              {SECTIONS.map((s, i) => (
                <li key={s.title} className="rounded-2xl border border-border/60 bg-card/40 p-4">
                  <div className="flex items-baseline gap-3">
                    <span className="font-display text-xl text-foreground">{i + 1}.</span>
                    <h3 className="font-display text-lg text-foreground">{s.title}</h3>
                  </div>
                  <p className="mt-2 text-sm leading-6 text-muted-foreground">{s.body}</p>
                </li>
              ))}
            </ol>

            <div className="mt-6 rounded-2xl border border-border/60 bg-card/50 p-4 text-sm leading-6 text-foreground/90">
              <strong className="font-display text-base">Demo flow recap:</strong>
              <ol className="mt-2 list-decimal space-y-1 pl-5 text-muted-foreground">
                <li>Click <span className="text-foreground">Start</span>. Dashboard streams normal events first.</li>
                <li>Watch the Anomaly Ramp climb. Trust score begins to drop on ghost_01.</li>
                <li>Risk tiles brighten. Alerts queue up with reasoning chips.</li>
                <li>Live Event Terminal highlights rows when malicious intent is detected.</li>
                <li>Click <span className="text-foreground">Reset</span> to wipe state and run another scenario.</li>
              </ol>
            </div>
          </motion.div>
        </motion.div>
      )}
      </AnimatePresence>
    </>
  );
}
