# AdPilot — Design & UX review

_Using the vendored `frontend-design`, `theme-factory`, `brand-guidelines` and
`webapp-testing` skills. Method: rendered the studio at desktop (1280) and mobile
(390), reviewed against the frontend-design methodology, **fixed the findings in code**,
then re-rendered every view to confirm._

## Fixed and verified (studio.html — 125 tests green, views re-rendered)

1. **Accent coherence.** The UI used three identities — generic SaaS **indigo**
   (`--accent #6366F1`), a blue→cyan logo gradient, and a teal→clay chip. Unified
   everything on the brand's own **teal `#0E7490` + clay `#C2905A`** (buttons, tabs,
   chips, links, logo, nav-active state, the `ok2` pill — all residual indigo removed).
2. **De-uppercased labels.** The tracked-out ALL-CAPS field/section labels (the
   commonest "AI-generated" tell) are now sentence case.
3. **Accessibility floor.** Added `prefers-reduced-motion` (shimmer/transitions stop)
   and a visible `:focus-visible` ring on every control.
4. **Distinctive typography.** Headings and stat numbers now use **Space Grotesk**
   (a display face) against Inter body text, so the product has a voice instead of
   default-Inter-everywhere.
5. **One primary action.** The duplicate top-bar "Generate" button is gone; the
   contextual Generate in the controls row is the single CTA.
6. **Real empty state.** With no brand the studio showed "—" placeholders and an inert
   control panel; it now shows an **"Add a brand to start"** invitation with a teal/clay
   icon and a clear CTA, and hides the dead controls.
7. **Styled selects.** The objective / variants / engine dropdowns are no longer raw
   browser `<select>`s — custom chevron and padding to match the inputs.
8. **Panel hierarchy (SaaS-card monotony).** Each settings panel title now carries a
   short teal→clay accent rule; the critical **API-keys panel** is elevated with its own
   border + halo; dashboard stat cards get a thin brand top-rule; the studio brand-strip
   is lifted onto its own surface. The screen reads as a designed system, not a card dump.

## Billing-model consistency (fixed in the same pass)

The UI still carried the **old spend-cap model** the credit system replaced:

- The dashboard showed **"Spend this month $X / $50 cap"** — replaced with
  **"Credits left N / total"** (teal meter, plan name), matching the no-cap credit model.
- The studio cost estimate showed a **USD figure** (`~$0.07/image`) — now shown in
  **credits** (1 credit = 1 image).
- Recent-campaign rows showed **`$X`** — now show **credits** and a **thumbnail** of the
  campaign's first image.

## Positives
Copy is strong — plain, active, explains each control. The dark-rail/light-content layout
is clean, and the EN/RO/EL/FR/DE switcher is present.

## Still open (architecture, not design)
`studio.html` (~1000 lines) and `api/app.py` (~1350 lines) are monoliths — fine at this
stage, but the planned React/Next frontend should componentise them, built with these
design skills rather than extending the single HTML file.
