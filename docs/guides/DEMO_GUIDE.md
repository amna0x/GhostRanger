# Demo Guide

## Start

Backend:

```text
uvicorn backend.main:app --reload --port 8000
```

Frontend:

```text
cd frontend
npm run dev
```

Open:

```text
User dashboard: http://localhost:5173/
Admin SOC:      http://localhost:5173/admin
```

## Demo Mode

Demo Mode uses deterministic seed:

```text
20260507
```

Default compromised user:

```text
ghost_05
```

Expected story:

```text
baseline -> behavior drift -> suspicious actions -> critical escalation/chain if enough evidence stacks
```

## Live Monitoring Demo

1. Switch system mode to Live Monitoring Mode.
2. Start monitoring.
3. Create or delete a folder inside `live_watch/`.
4. Open the admin SOC page and watch the telemetry feed.
5. Run normal dev commands such as npm/git/python; they should remain normal.
6. Run a safe recon command such as `netstat`; it should become suspicious.
7. Do not run destructive real security changes on your machine unless you intend to test them.

## Expected Color System

```text
Normal            green
Suspicious        amber
Critical Threat   red
Risk/watch tiles  amber
```
