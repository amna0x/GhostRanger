import { useNavigate } from 'react-router-dom';
import { BGPattern } from '@/components/ui/bg-pattern';
import { ArrowLeft, ShieldAlert } from 'lucide-react';

const MEMBERS = [
  {
    name: 'Amna Mahmood',
    program: 'BSCS 6th (A)',
    institute: 'Gomal University, Dera Ismail Khan',
    role: 'Threat Detection / Backend ML',
  },
  {
    name: 'Eman Siddqui',
    program: 'BSCS 6th (A)',
    institute: 'Gomal University, Dera Ismail Khan',
    role: 'Frontend Engineering / UX',
  },
  {
    name: 'Insha ur Rehman',
    program: 'BSSE 6th (B)',
    institute: 'Gomal University, Dera Ismail Khan',
    role: 'Telemetry / SOC Console',
  },
];

export function TeamPage() {
  const navigate = useNavigate();
  return (
    <div className="relative isolate min-h-screen bg-background text-foreground">
      <BGPattern
        variant="grid"
        mask="fade-edges"
        size={72}
        fill="hsl(var(--foreground) / 0.12)"
        className="opacity-[0.75]"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 z-0 bg-[radial-gradient(circle_at_top,hsl(var(--foreground)/0.08),transparent_55%)]"
      />

      <main className="relative mx-auto w-full max-w-5xl px-5 py-12">
        <button
          type="button"
          onClick={() => navigate(-1)}
          className="mb-8 inline-flex items-center gap-2 rounded-full border border-border/60 bg-card/40 px-3 py-1.5 text-xs uppercase tracking-[0.2em] text-muted-foreground transition hover:text-foreground"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back
        </button>

        <header className="flex items-center gap-4">
          <div className="grid h-14 w-14 place-items-center rounded-2xl border border-border/60 bg-card/60 shadow-neon">
            <ShieldAlert className="h-7 w-7" />
          </div>
          <div>
            <p className="text-[11px] uppercase tracking-[0.32em] text-muted-foreground">GhostRanger</p>
            <h1 className="font-display text-4xl text-foreground">Built by</h1>
          </div>
        </header>

        <p className="mt-6 max-w-3xl text-base leading-7 text-muted-foreground">
          GhostRanger is a final-year project by three undergraduates from Gomal University, Dera Ismail Khan,
          built end-to-end over fourteen intense days for the DevArena event. We set out to prove that an
          insider-threat detection stack — anomaly modeling, real-time telemetry, SOC tooling, breach narration —
          doesn&apos;t need a vendor budget. Just a clear mental model, ruthless scope cuts, and the willingness to
          rewrite the same module five times until it actually breathes.
        </p>

        <section className="mt-10 grid gap-5 md:grid-cols-3">
          {MEMBERS.map((m) => (
            <article
              key={m.name}
              className="rounded-3xl border border-border/60 bg-card/50 p-6 transition hover:border-border/80"
            >
              <p className="text-[10px] uppercase tracking-[0.32em] text-muted-foreground">{m.role}</p>
              <h2 className="mt-3 font-display text-2xl text-foreground">{m.name}</h2>
              <p className="mt-3 text-sm text-foreground/90">{m.program}</p>
              <p className="mt-1 text-sm text-muted-foreground">{m.institute}</p>
            </article>
          ))}
        </section>

        <section className="mt-12 rounded-3xl border border-border/60 bg-card/40 p-7">
          <h3 className="font-display text-2xl text-foreground">What went into this</h3>
          <ul className="mt-4 space-y-3 text-sm leading-7 text-muted-foreground">
            <li>
              <strong className="text-foreground">Isolation Forest</strong> trained on synthetic ghost-user baselines —
              login windows, action mix, sensitivity scores, session length, weekday signature. Trust collapses only
              when the deviation is structural, not coincidental.
            </li>
            <li>
              <strong className="text-foreground">Live Windows telemetry</strong> — 4688 process spawns, 4104 ScriptBlock
              logging, Sysmon, firewall posture, file system watch. Wired into the same detector that powers Demo Mode
              so the math stays honest.
            </li>
            <li>
              <strong className="text-foreground">SOC Console</strong> — endpoint fleet, alert queue by severity,
              attack-chain correlation, investigation drawer. Built so a judge can land on the dashboard cold and
              follow a story without explanation.
            </li>
            <li>
              <strong className="text-foreground">AI Assistant</strong> with provider abstraction (Gemini wired,
              swappable). Surfaces context-aware answers from the live dashboard snapshot.
            </li>
            <li>
              <strong className="text-foreground">Dark + light parity, motion polish, accessibility</strong> — every
              panel reflows on small laptops, every tone token derives from CSS variables, every animation respects
              prefers-reduced-motion.
            </li>
          </ul>
          <p className="mt-6 text-sm leading-7 text-muted-foreground">
            Fourteen days. Three people. One repository. We argued, we shipped, we rewrote our own commits at 3 AM.
            If anything in here surprises you — that&apos;s the point.
          </p>
        </section>
      </main>
    </div>
  );
}
