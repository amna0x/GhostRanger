# PRODUCT.md — GhostRanger

## Register
product

## Product Purpose
GhostRanger is an insider-threat detection console. It streams behavioral telemetry, scores deviation with an Isolation Forest plus rule engine, and renders trust degradation, attack chains, and an executive narrative for analysts and judges in real time.

## Users
- **SOC analysts** triaging trust drops, attack chains, and endpoint health on a wide monitor under office light. Skim-first: glance, decide, drill.
- **Demo audiences and Gomal DevArena judges** watching a live walkthrough in an auditorium with strong projector light. The screen must read across the room.
- **Security students** exploring how anomaly scoring and trust decay actually look when a process misbehaves.

## Brand
Operator-grade observability. Tinted monochrome, not pure black. Cyan is the trust hue but used as a signal not as wall-to-wall decoration. Type-first; data is the protagonist.

## Tone
Direct, technical, calm under pressure. No marketing fluff. Numbers, time, severity, action. No exclamation points. No filler verbs.

## Anti-references
- SaaS pastel dashboards (Linear / Vercel marketing pages reskinned as security).
- Neon-on-pure-black "cyberpunk" SOC dashboards. Garish, training-data reflex.
- Bento card grids of identical metric tiles with gradient accents.
- Glassmorphism everywhere by default.
- Stripe-border alerts on the left edge of cards.
- Gradient text headers.

## Strategic Principles
1. Trust is the protagonist. Every layout draws the analyst's eye to the trust score and what moved it.
2. Severity drives weight. Critical findings get type and color budget. Routine noise gets aggregated, dimmed, or hidden.
3. Read across the room. Type scale and contrast tested for a projector, not a Retina laptop.
4. Same data, two registers. Analyst dashboard and SOC console share tokens but differ in density and chrome.
5. No invented incidents. The UI never claims more than the detector grounded.

## Surfaces
- `/` Landing (Three.js anomalous-matter hero, primary CTA into login or dashboard).
- `/login`, `/signup` auth.
- `/dashboard` end-user trust console.
- `/admin` SOC operations console.
