# GhostUser - AI Rules & Standards

## The Failsafe Protocol (CRITICAL)
If conversation history reaches 85% capacity or the user types `COMPACT`:
1. Stop all coding.
2. Generate a **CONTEXT HANDOFF** summary:
   - Core Objective
   - Current Progress (Done/Pending)
   - Code Snapshot of the AI Engine logic
   - Resolved Hurdles (failed attempts to avoid repeating)
   - Active Constraints

## Tech Stack Rules
- **Backend (Python/FastAPI):**
  - Use Type Hints for all function signatures.
  - Keep AI logic in `engine/` (or `ai_module.py`) and routes in `api/` (or `main.py`).
  - Use `pydantic` for request/response validation.
  - CORS enabled for React dev server (`localhost:5173` / `localhost:3000`).
- **Frontend (React):**
  - Functional components with Hooks only.
  - Tailwind CSS for all styling (no external CSS files).
  - Use `Recharts` for all behavioral trend graphs.

## Coding Style
- **No Premature Abstraction:** Write clear, functional code before trying to make it "perfectly" modular.
- **Naming:** Variables must describe "WHAT" they are (e.g., `user_trust_score` not `ts`).
- **Comments:** Only explain the "WHY." Code should explain the "WHAT."

## Things to Never Do
- Never hardcode "malicious" patterns; the system must detect them via deviation.
- Never use heavy Deep Learning models (stick to Scikit-learn for the 14-day cycle).
- Never commit `models/` retrained on broken data — always verify CSV sample first.

---

## TARGET: 1st Prize + Best Architecture Award

This project must win **1st position** AND **Best Architecture Award**. Every design decision is graded against:

1. **Will it wow the judges in a 5-min pitch?**
2. **Will an architecture-aware judge see the modularity?**
3. **Will it run flawlessly during the demo (no live wifi assumptions)?**

### Architecture Principles (binding — drives Best Architecture award)
- **Strict layer separation:** Simulation → AI Engine → API → Frontend. Each layer importable + testable in isolation. No cross-layer leaks.
- **Single source of truth:** All domain constants live in `config.py`. No magic numbers in business logic.
- **Pure inference layer:** `ai_module.ThreatDetector` is stateless w.r.t. business logic — it scores + reasons. State (history, alerts) is explicit, optional, observable.
- **Schema-first APIs:** Every endpoint validates with Pydantic. FastAPI auto-docs at `/docs` are part of the deliverable — show them to judges.
- **Frontend mirrors backend:** React `api/` module mirrors backend route shape. `hooks/` for data fetching. `components/` for pure UI. No fetch calls inside components.
- **Reasoning as a first-class output:** "Why" is shipped with every score. Judges should see *interpretable* AI, not a black box.
- **Demo-resilient:** Pre-seeded data, offline-capable, no external API dependencies. Live simulator endpoint for on-stage event injection.
- **Diagrams matter:** Keep an architecture diagram in README/pitch deck. "Simulation Engine → Data → AI Analysis → Risk Score → Dashboard" — show this visually.

### Wow Factors (engineer for these specifically)
- **Real-time trust meter** that physically drops on screen during anomaly injection.
- **Reasoning chips** under each alert: "off-hours · sensitive resource · short session." Judges remember interpretability.
- **Live simulator panel** in dashboard — judge clicks "Inject Anomaly," watches trust score plummet.
- **API docs link** visible in UI footer — pivots a "what's under the hood?" question into a quick win.
- **Multi-user grid** showing trust degradation across the org, not just one user.

---

## Gomal DevArena - Event Rules (binding)

### Event
- **Organizer:** AWS Cloud Club, Gomal University DIK.
- **Type:** D.I. Khan's biggest open-software competition (FYP exhibition).
- **Register:** https://awscloudclubgu.page.gd
- **Fee:** 1500 PKR, non-refundable.

### Eligibility
- Undergrad only. Same institution per team. 1-3 members.
- Allowed institutions: Gomal Univ (all campuses), Qurtaba, Sarhad DIK Campus, Agriculture Univ DIK, Govt Boys/Girls Degree Colleges 1/2/3 DIK.
- Cross-univ teams, post-grads, faculty, outsiders: ineligible.

### Timeline
- **Registrations Open:** April 23, 2026, 8:00 PM PKT.
- **Registration Deadline:** May 3, 2026, 11:59 PM PKT.
- **Open House Exhibition:** TBA.
- **Prize Distribution:** TBA.
- **Action:** Start development immediately on registration.

### Hard Rules
- Project must be **original**. Plagiarism / pre-built commercial = instant disqualification.
- Bring own laptop + own internet (mobile hotspot).
- Be on time. Late arrival or early leave = disqualification risk.
- Winners must be physically present at prize ceremony.
- Carry original Univ/College ID card on event day.
- Judges' decisions final and binding.

### Evaluation (weights drive priorities)
- **Presentation & Pitch — 30%:** Explain problem, solution, business value clearly. Build a tight demo script. Practice it.
- **Innovation & Creativity — 30%:** Behavioral-first cybersecurity = our differentiator. Push the trust-degradation narrative.
- **Technical Implementation — 20%:** Clean code, robust APIs, working ML pipeline.
- **UI/UX — 10%:** Tailwind polish + Recharts trust meter. Don't over-invest past this cap.

### Build Priorities (derived from weights)
1. **Demo flow first** (Pitch 30%): scripted walkthrough — normal user → anomaly injection → trust score drops → alert fires.
2. **Story / innovation hook** (30%): "Trust as a continuous metric, not a binary gate."
3. **Working code** (20%): no crashes mid-demo. Pre-seed data. Keep everything offline-capable (judges' wifi may fail).
4. **UI polish last** (10%): clean dashboard, but cap effort.

### Prizes (for motivation)
- 1st: Rs 6,000 + Shield + AWS Swag.
- 2nd: Rs 4,000 + Shield + AWS Swag.
- Best Architecture: Rs 2,000 + Certificate. **Architecture award = our second target. Modular design matters.**
- All: Participation cert.
- Winners featured on AWS international platform.

### Contact
- AWS Cloud Club Official: 0370 5682022
- Muhammad Awais: 03258616389
- Muhammad Arshad: 03155985066
- Email: awscloudclub.gu@gmail.com
- Address: Gomal University DIK Main Campus, Multan Road, DIK.
