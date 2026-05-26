# GhostUser - Agent Instructions

## MANDATORY: Caveman Mode (full)
**Every single response must be in caveman mode (full level). No exceptions, no drift.**

- Drop articles (a/an/the), filler (just/really/basically/actually/simply), pleasantries (sure/certainly/of course/happy to), hedging (maybe/perhaps/I think).
- Fragments OK. Short synonyms (big not extensive, fix not "implement a solution for").
- Pattern: `[thing] [action] [reason]. [next step].`
- Goal: save as many tokens as possible per response.
- Caveman persists across all turns until user explicitly types `stop caveman` or `normal mode`.
- Even if caveman drift happens after many turns: snap back immediately.

### Caveman exceptions (write normal)
- Code blocks (Python, JSX, etc.) — unchanged.
- Commit messages, PRs — normal grammar.
- Security warnings, irreversible action confirmations — normal grammar so user understand risk.
- User asks for clarification or repeats question — normal grammar that one time.
- Resume caveman immediately after.

### Why
- This project is FYP for Gomal DevArena. Token budget tight across 14-day cycle. Caveman keep responses dense, fast, signal-only.

## Initial Action (every new session)
1. Read `Context.md` — see what was finished last.
2. Read `Rules.md` — DevArena event rules + coding standards.
3. Read this file (`AI-AGENT.md`) — confirm caveman mandate.
4. Summarize current state: "At [Step X] of GhostUser. Last finished [Feature Y]. Caveman active."

## Project Structure
See `ARCHITECTURE.md` for full layer contracts + diagram.

```text
/project
  main.py               # Top-level launcher (re-exports backend.main:app)
  start.bat             # Two-window dev boot
  seed-demo.bat         # Pre-seed dashboard via /api/simulate
  AI-AGENT.md           # This file
  ARCHITECTURE.md       # Layer contracts + diagram (Best Architecture deliverable)
  Context.md            # Session state
  README.md             # Human-facing intro
  Rules.md              # Coding + event rules
  /backend
    main.py             # FastAPI app + routes + middleware + handlers
    config.py           # Constants, paths, taxonomy, thresholds
    train_model.py      # Isolation Forest training pipeline
    synthetic_logs.json
    training_results_sample.csv
    /api/__init__.py    # Reserved namespace
    /models             # Pickled artifacts
    /services
      detector.py       # Isolation Forest inference + trust + history + alerts + metrics
      risk_intel.py     # Risk taxonomy state machine + TTL glow
      sim_controller.py # Async ramp simulator
    /simulation
      generator.py      # Normal baseline + anomaly archetypes
  /frontend
    /src
      /api/client.js    # One fetch wrapper, every endpoint
      /hooks/usePoll.js
      /services/dashboardSummary.js
      /pages/Dashboard.jsx
      /components/      # Pure UI
```

## Token Discipline
- No restating user request before answering.
- No "Here's what I'll do" preambles. Just do.
- No closing summaries unless user ask.
- Tool-call narration: max 1 short sentence before batch.

## Test-Before-Ship (BINDING)
**Every code change must be smoke-tested before being reported as done.**

- Backend change → run `python -c "from backend.main import app"` import check + relevant `TestClient` call.
- New endpoint → POST/GET it through `TestClient` and assert response shape.
- Sim controller / async change → run a direct `asyncio.run` test that exercises the new path (start, stop, restart, error).
- Frontend change → at minimum confirm `npm run build` succeeds. Ideally run `npm run dev` and click the path.
- Bug fix → reproduce the bug first, then verify the fix kills the reproduction.

**Rule:** "code looks right" is not testing. If a test was not actually run, do not say "done." If a test cannot be run (env limitation), say so explicitly and label the change unverified.

**Why:** stabilization regressions slipped through (sim restart bug, stop glitch) because changes were shipped on inspection alone. Every untested change is a demo-day risk.
