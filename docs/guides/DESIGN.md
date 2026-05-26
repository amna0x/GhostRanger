# DESIGN.md — GhostRanger

## Color strategy
Restrained, dark default. Tinted neutrals toward a deep azure (210h, low chroma). One signal accent (cyan-azure) used for trust, focus, and live indicators. Severity carries its own color budget: amber for suspicious, rose for critical. Light theme inverts the same hues, never pure white.

## Tokens (HSL, on dark)

| Role | Token | Value |
|---|---|---|
| background | `--background` | `220 14% 4%` (deep tinted near-black, not `#000`) |
| foreground | `--foreground` | `210 15% 96%` (warm white, not `#fff`) |
| card | `--card` | `218 14% 7%` |
| muted | `--muted` | `218 12% 15%` |
| muted-foreground | `--muted-foreground` | `216 8% 72%` |
| border | `--border` | `218 12% 22%` |
| primary (signal cyan) | `--primary` | `188 78% 56%` (softer than pure 180 100% 50%) |
| accent | `--accent` | `268 60% 64%` (used <5%, never in body copy) |
| destructive | `--destructive` | `352 78% 60%` |
| chart trust | `--chart-trust` | `200 86% 60%` |

Pure `#000` and `#fff` are banned. Cyan never lands at full chroma anywhere larger than a 12 px badge.

## Typography
- Family: Inter for body, Inter (display class with tighter tracking, `-0.02em`) for headings, Geist Mono optional for command surfaces.
- Scale (rem): `0.6875, 0.75, 0.875, 1, 1.25, 1.5, 1.875, 2.25, 3, 4`. Steps stay ≥ 1.25 ratio at the top.
- Eyebrows: `0.6875rem`, uppercase, tracking `0.32em`, `--muted-foreground`.
- Body line length capped at 70ch where prose appears.

## Spacing rhythm
- Section gap: `1.5rem` baseline, bumped to `2rem` at xl.
- Panel padding: `1.5rem` (panel), `1.2rem` (panel-tight).
- Card grids favor 2 / 3 column on xl, never 4 identical tiles.

## Components
- `.panel`, `.panel-tight` are the only two card surfaces. No nested cards.
- Buttons: `.primary-button` (solid, contrast inverse), `.secondary-button` (1 px tinted border), `.top-link` (chip).
- Trust meter: SVG circle with `stroke-dashoffset` transition 700 ms ease.
- Status badges: 1 px border with translucent tint of severity color. No left-stripe.

## Motion
- Easing: `cubic-bezier(0.16, 1, 0.3, 1)` (ease-out-expo).
- Durations: 180 ms for hover, 400 ms for stroke/color transitions, 700 ms for trust meter sweep.
- Never animate width/height/padding. Only transform, opacity, stroke-dashoffset.

## Loading
- Route-level fallback: tinted backdrop, dim ghost glyph, animated scanning bar (no spinner). Stays under 400 ms perceptually for cached chunks.

## Theme
Dark is default because the scene is "SOC analyst in dim office, projector demo in auditorium." Light theme exists for accessibility but uses the same tinted hues, never `#fff`.
