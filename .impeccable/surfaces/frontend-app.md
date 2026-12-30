---
version: 1
slug: "frontend-app"
primary_target: "frontend/app"
related_targets: []
---

# Surface brief: GridGuard app (frontend/app, all six screens)

Scope: the whole GridGuard web app. Mode: **Operate**. The primary user is the fraud analyst working at a desk under office light on a large screen. Secondary viewer: the jury, watching a projected live demo. The core task: decide which meters to inspect next, and see the pipeline at work. Content is synthetic until the API exists, and it is labelled as such. Constraints: French UI, WCAG AA when projected, a pause control on live views, reduced motion respected. The user explicitly asked for a "WOW" interface with plenty of animation. Here, motion carries live state: data flowing, isolines reshaping, alerts landing.

## Direction contract

THESIS: GridGuard reads network losses the way a forecaster reads the weather. Losses are a pressure field over Casablanca, drawn as live isolines, fronts and vigilance levels (yellow, orange, red). The design refuses the dark neon control room and the white SaaS card grid.

OWN-WORLD: The ground is cool bulletin paper, #EEF2F5. The shell is a navy bulletin bar, #17212B, with white type. On the map, the sea is #CFE3EE and the land #F1EFE8. Vigilance colours are reserved for state: green #3E9B5F, yellow #F2C230, orange #E8742A, red #B3261E. Data blue is #2B6CB0. Type is Barlow Condensed for bulletin headings and figures, Barlow for the UI, with tabular numerals. There are no cards-as-scaffold: work areas are separated by rules and bands, not by floating boxes.

STORY: The analyst sees where the losses concentrate today, understands why a customer is flagged, and plans inspections. The jury sees data travel from Kafka to Gold.

FIRST VIEWPORT: A navy bulletin bar at the top carries the nav, the live clock and the pause control. Under it, a full-width map of Casablanca with live loss isolines and a front line takes about 65 % of the width. On the right sits the vigilance column: counts per level, the KPI strip, and live alerts. The primary action, "Planifier le contrôle", is on each alert. The signature move is the isolines and front that reshape when alerts arrive. The pipeline screen reuses the same move as wind-like streamlines.

FORM: grounded candidate #1 of my ordered list (the IMPECCABLE'S PICK, chosen by the user), seed:c34850e4a9d74573.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
