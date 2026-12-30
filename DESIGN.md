---
name: GridGuard
description: Bulletin des pertes non techniques, read like a weather bulletin over Casablanca.
colors:
  ink: "#17212b"
  ink-2: "#263442"
  ink-soft: "#c9d4de"
  paper: "#eef2f5"
  panel: "#ffffff"
  band: "#e3e9ee"
  rule: "#d3dce3"
  muted: "#4e5d6b"
  sea: "#cfe3ee"
  sea-line: "#9cc2d6"
  coast: "#6f9bb3"
  land: "#f1efe8"
  data: "#2b6cb0"
  vig-green: "#3e9b5f"
  vig-yellow: "#f2c230"
  vig-orange: "#e8742a"
  vig-red: "#b3261e"
  vig-red-deep: "#931f18"
  vigilance-wash: "#fbf3d0"
  layer-bronze: "#9a5b24"
  layer-silver: "#6b7a88"
  layer-gold: "#b8901b"
typography:
  display:
    fontFamily: "Barlow Condensed, Barlow, sans-serif"
    fontSize: "34px"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.02em"
  figure:
    fontFamily: "Barlow Condensed, Barlow, sans-serif"
    fontSize: "28px"
    fontWeight: 700
    lineHeight: 1.25
    fontFeature: "\"tnum\" 1"
  title:
    fontFamily: "Barlow Condensed, Barlow, sans-serif"
    fontSize: "19px"
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "0.04em"
  nav:
    fontFamily: "Barlow Condensed, Barlow, sans-serif"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: 1.5
    letterSpacing: "0.06em"
  body:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  body-sm:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 400
    lineHeight: 1.375
  button:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "14px"
    fontWeight: 600
    lineHeight: 1
  label:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "13px"
    fontWeight: 500
    lineHeight: 1.5
  caption:
    fontFamily: "Barlow, system-ui, sans-serif"
    fontSize: "12px"
    fontWeight: 600
    lineHeight: 1.5
    letterSpacing: "0.06em"
rounded:
  hairline: "2px"
  sm: "4px"
  full: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  row: "10px"
  md: "12px"
  lg: "16px"
  xl: "24px"
  2xl: "32px"
components:
  bulletin-bar:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.panel}"
  nav-link:
    textColor: "{colors.ink-soft}"
    typography: "{typography.nav}"
    padding: "21px 12px"
  nav-link-active:
    textColor: "{colors.panel}"
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.panel}"
    typography: "{typography.button}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    height: "40px"
  button-primary-hover:
    backgroundColor: "{colors.ink-2}"
  button-ghost:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    typography: "{typography.button}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    height: "40px"
  button-ghost-hover:
    backgroundColor: "{colors.band}"
  button-danger:
    backgroundColor: "{colors.vig-red}"
    textColor: "{colors.panel}"
    typography: "{typography.button}"
    rounded: "{rounded.sm}"
    padding: "0 16px"
    height: "40px"
  button-danger-hover:
    backgroundColor: "{colors.vig-red-deep}"
  button-row-action:
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0 10px"
    height: "32px"
  button-row-action-hover:
    backgroundColor: "{colors.band}"
  button-row-action-done:
    backgroundColor: "rgba(62,155,95,0.15)"
    textColor: "{colors.ink}"
  input-field:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.sm}"
    padding: "0 8px"
    height: "40px"
  vigilance-chip-rouge:
    backgroundColor: "{colors.vig-red}"
    textColor: "{colors.panel}"
    rounded: "{rounded.hairline}"
    padding: "2px 8px"
  vigilance-chip-orange:
    backgroundColor: "{colors.vig-orange}"
    textColor: "{colors.ink}"
    rounded: "{rounded.hairline}"
    padding: "2px 8px"
  vigilance-chip-jaune:
    backgroundColor: "{colors.vig-yellow}"
    textColor: "{colors.ink}"
    rounded: "{rounded.hairline}"
    padding: "2px 8px"
  vigilance-chip-vert:
    backgroundColor: "{colors.vig-green}"
    textColor: "{colors.ink}"
    rounded: "{rounded.hairline}"
    padding: "2px 8px"
  status-done:
    backgroundColor: "rgba(62,155,95,0.15)"
    textColor: "{colors.ink}"
    padding: "2px 6px"
  status-fraud:
    backgroundColor: "{colors.vig-red}"
    textColor: "{colors.panel}"
    padding: "2px 6px"
  record-tile:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    padding: "12px"
---

# Design System: GridGuard

## Overview

**Creative North Star: "The Loss Weather Bulletin"**

GridGuard reads network losses the way a forecaster reads the weather. Non-technical losses are a pressure field over Casablanca: live isolines, a front line with barbs, and four vigilance levels. Every screen is an issue of a printed bulletin, with a navy masthead, cool bulletin paper, a title set in condensed capitals and an "Émis le …" issue line under it. The map is a schematic chart with sea, land, coast, a compass rose and a scale bar, not a tile-server basemap.

The density is that of an operations desk on a large screen, and it must survive a video projector. Work areas are separated by rules and bands, not by floating boxes. A heavy 2px ink rule opens each page and each figure strip, 1px pale rules separate rows, and a pale band marks hover, empty and loading states. Motion carries live state and nothing else: isolines reshape when alerts land, pings spread from the alert's district, counters roll, and a live dot pulses in the masthead. A pause control always sits in the masthead, and reduced motion collapses every animation.

The world rejects both the dark neon control room and the white SaaS card grid. It is light, inked and printed.

**Key Characteristics:**
- Cool paper ground under a navy bulletin masthead with white type.
- Four vigilance hues mean state. Yellow doubles as the "now" marker.
- Barlow Condensed capitals for headings, figures and navigation. Barlow for reading. Tabular numerals on every figure.
- Rules and bands as structure. Nearly square corners. One shadow in the whole system.
- A schematic cartographic map with isolines and a loss front as the signature.

## Colors

A cool, printed palette: navy ink on blue-grey paper, a cartographer's sea and land, one data blue, and four vigilance hues kept for state.

### Primary
- **Bulletin Navy** (ink): the masthead background, all body text, 2px structural rules, the map frame, primary buttons and the billed-energy line in charts. It is the voice of the bulletin.
- **Masthead Navy, lifted** (ink-2): hover on primary buttons and on the masthead pause control, and the background of the masthead role select.

### Secondary
- **Data Blue** (data): measured quantities that are not a verdict. It draws the injected-energy line, the expected-consumption profile, the "running" state in the pipeline, and the keyboard focus ring.

### Tertiary (vigilance, state only)
- **Vigilance Green** (vig-green): within normal range, a fully passed quality check, a completed step, and large "expected yield" figures. At 15% over paper or panel (`rgba(62,155,95,0.15)`) it becomes the **done / planned tint**: the background of "Planifié" and "Conforme" labels and of a row action once it is done, always with ink text.
- **Vigilance Yellow** (vig-yellow): the first alert level. It is also the "now" marker: the current-page underline in the masthead, the live dot, the wash on a freshly landed alert, and text selection.
- **Vigilance Orange** (vig-orange): the second level, and the loss hatching between injected and billed energy.
- **Vigilance Red** (vig-red): the top level, the loss front and its barbs, confirmed fraud, anomaly markers and destructive actions. **Deep Red** (vig-red-deep) is its hover only.
- **Vigilance Wash** (vigilance-wash): the pale start of the exploration cube's heat ramp, which then runs through yellow, orange and red.

### Neutral
- **Bulletin Paper** (paper): the page ground.
- **Panel White** (panel): inputs, ghost buttons, diagram nodes and selectable record tiles, so that things you can act on lift off the paper.
- **Band Grey** (band): hover rows, skeleton loaders, meter tracks and inline code.
- **Hairline Rule** (rule): row dividers, chart gridlines and resting tile borders.
- **Slate Muted** (muted): labels, issue lines, captions and axis text (6.0:1 on paper).
- **Masthead Mist** (ink-soft): inactive nav and secondary text on the navy masthead (10.8:1 on ink).
- **Sea**, **Sea Line**, **Coast** and **Land** (sea, sea-line, coast, land): the map only. Sea fill with a faint line hatch, a coast stroke that also draws the compass ring, and a warm land fill that doubles as the text halo on map labels.
- **Medallion Layers** (layer-bronze, layer-silver, layer-gold): Bronze, Silver and Gold only, as 6px header bands in the catalogue and the serving colour in the pipeline diagram.

### Named Rules
**The State-Only Rule.** Green, orange and red appear only when they mean a vigilance level, a result or a destructive action. Yellow means level one or "now". No vigilance hue is decorative, except in the logo mark, which draws three nested isolines in yellow, orange and red.

**The Ink-On-Vigilance Rule.** Text on a vigilance fill is navy ink, except on red, which takes white. Ink on green is 4.7:1, ink on yellow 9.7:1, ink on orange 5.4:1, white on red 6.5:1.

**The Large-Green Rule.** Vigilance green sits at 3.1:1 on paper, too light for small text. Green as text is reserved for large figures (28px and up, bold). At small sizes, carry green state as a fill with ink text: the solid fill for a vigilance level or a passed check, the 15% tint for "done" and "planned".

## Typography

**Display Font:** Barlow Condensed (fallback Barlow, sans-serif), weights 500–700
**Body Font:** Barlow (fallback system-ui, sans-serif), weights 400–700
**Label/Mono Font:** the platform monospace, only for dataset and column identifiers (`gridguard.features`, catalogue table names)

**Character:** A bulletin pairing. Condensed grotesque capitals do the work of a weather-service masthead and its figures, and the regular-width Barlow reads cleanly at desk distance and through a projector.

### Hierarchy
- **Display** (700, 34px, line-height 1, 0.02em, uppercase): one page title per screen, sitting on a 2px ink rule. KPI figures on detail pages also use 34px.
- **Figure** (700, 28px, line-height 1.25, tabular): KPI values in the figure strips and vigilance counts (30px). Units drop to 17px beside the figure.
- **Title** (700, 19px, 0.04em, uppercase): section titles, with a muted 13px aside to their right (scope, unit, "valeurs simulées", or a link). Sub-section titles step down to 17px.
- **Nav** (600, 15px, 0.06em, uppercase): masthead navigation and the live/paused status. The wordmark is 22px, 0.08em. The clock is 20px tabular.
- **Body** (400, 15px, line-height 1.5): the reading size and the input size. Lead paragraphs step up to 16px and cap at 75ch.
- **Body small** (400, 14px): tables, alert reasons, buttons (at 600).
- **Label** (500, 13px, muted): figure labels, filter labels, legends and chart captions. This is the most used size in the build.
- **Caption** (600, 12px, 0.06em, uppercase, muted): table column headers only. Lowercase 12px muted is used for timestamps and simulated-data notes.

### Named Rules
**The Tabular Figures Rule.** Every number that can change or be compared (counters, scores, percentages, customer ids, the clock, axis labels) is set with tabular numerals, so live figures never jitter.

**The Condensed-Is-Bulletin Rule.** Barlow Condensed is for headings, figures, navigation and diagram node titles. Sentences, reasons and table cells are always in Barlow.

## Layout

The page is a single centred column, up to 1600px, with 24px gutters (16px on phones), 24px above the content and 64px below. The navy masthead is sticky and runs full width.

Work screens use an asymmetric two-column grid from 1280px: a flexible main column holding the map, chart or list, and a fixed 380–440px side column for vigilance, figures and the live feed. The columns are 32–40px apart, and rows 32px apart. Below 1280px the side column stacks under the main one. Figure strips sit between 2px ink rules (`border-y`) and divide their cells with 1px rules, in 2, 3 or 6 columns.

The spacing rhythm is tight: 4px inside chips, 8px between inline items, 10px vertical padding on list and table rows, 12px inside figure cells and under section titles, 16px for button padding, 24px under the page head, and 32px between work areas.

Responsive behaviour: below 1024px the nav drops to its own row and scrolls sideways. At 640px and below:
- The masthead is two rows: the logo row (mark, wordmark, live dot, clock, pause) and a full-width nav row that scrolls horizontally. The role select and the "Données simulées" tag are hidden there.
- Map and chart lettering is set in viewBox units through shared lettering classes, and doubles so labels keep their printed size as the SVG shrinks: district names 15 to 30, loss percentages 14 to 28, chart axis text 15 to 30.
- Only red-vigilance districts (loss 15 % and up) keep their name and percentage labels. The other district labels, the isoline values and the map decor (compass rose, scale bar, sea name) are hidden.

Wide tables scroll horizontally inside their section, with a 640px minimum.

## Elevation & Depth

The system is flat and printed. Depth comes from ink weight and tone: 2px navy rules for structure, 1px pale rules between rows, band grey for hover and loading, and panel white for anything you can act on. On the map, labels are lifted by a 4px land-coloured halo painted behind the text, and the hovered district gets a 2.4px ink outline with an 8% ink tint.

### Shadow Vocabulary
- **Masthead lift** (`box-shadow: 0 2px 10px rgba(23,33,43,0.25)`): only under the sticky bulletin bar, so content scrolling beneath it reads as passing under the masthead.

### Named Rules
**The One Shadow Rule.** The masthead is the only element with a shadow. Panels, tiles, inputs and buttons stay flat. Focus, selection and hover are shown with border weight, tone and the focus ring.

## Shapes

The corners are nearly square, as on print. Vigilance chips, focus rings and diagram nodes use a 2px hairline radius. Buttons, inputs and selects use 4px. Only the live dot, map points and lineage step markers are round. The map and diagram frames, the figure strips and the selectable tiles have square corners and 2px borders.

Recurring geometry comes from cartography: nested isolines every 2 points from 8 to 18 % (solid at 8, 12 and 16, dashed between), the loss front as a red line with triangular barbs, sea hatching, and a hatched gap between injected and billed energy. The logo mark is three nested isolines around a red point.

## Components

### Buttons
Compact and inked, with a firm 40px target and no ornament.
- **Shape:** gently squared (4px).
- **Primary:** navy fill, white 14px semibold label, 16px side padding, 40px tall. Hover lifts to ink-2. Disabled turns slate grey.
- **Ghost:** panel white with a 25% ink border. Hover darkens the border to 60% and fills with band grey.
- **Danger:** vigilance red with white text, deep red on hover. Kept for the right-to-erasure action.
- **Row action** ("Planifier le contrôle"): 32px tall, 13px semibold, transparent with a 25% ink border, band fill and a full ink border on hover. Once done, it disables into a borderless "Planifié" in ink on the 15% green tint.
- **Focus:** a 2px data-blue ring, offset 2px, on every interactive element.

### Vigilance chips
- **Style:** a solid vigilance fill with a 2px radius, semibold, 13px (12px in dense rows), with ink text or white on red. They carry a score (`0,93`) or "Vigilance rouge". Vigilance counts use the same fills as larger blocks with a 30px condensed figure.

### Status labels
- **Style:** square-cornered, 13px semibold, 2px 6px padding, in table cells where a row's outcome is recorded.
- **Done / planned:** "Planifié" and "Conforme" in ink on the 15% green tint.
- **Fraud:** "Fraude confirmée" in white on solid vigilance red.
- **Quality checks:** a 12px "Réussie" chip on solid green or "Partielle" on orange, both with ink text, followed by the exact pass rate in tabular semibold (`99,8 %`). There is no bar: every rate sits above 99.5 %, so a bar would show nothing.

### Record tiles (catalogue)
- **Corner Style:** square.
- **Background:** panel white.
- **Border:** 2px hairline-rule grey at rest, 50% ink on hover, full ink when selected (`aria-pressed`). Unrelated tiles fade to 35% opacity during lineage tracing.
- **Internal Padding:** 12px.
- These are selectable records, not layout containers.

### Inputs / Fields
- **Style:** panel white, a 30% ink border, 4px radius, 40px tall, 15px text. The label sits above in 13px muted medium. Placeholder in a mid slate.
- **Focus:** the global data-blue ring.
- **Masthead select:** ink-2 fill, a 40% mist border, white text.

### Navigation
- **Style:** a sticky navy bulletin bar holding the wordmark, six condensed uppercase links (15px, 0.06em), the "Données simulées" tag, the role select, the live status with a pulsing yellow dot, a tabular clock and the pause button.
- **States:** inactive links in mist, white on hover and when current. The current page also carries a 3px yellow underline that scales in from the centre (300ms, expo-out).
- **Mobile:** below 1024px the links move to a full-width, sideways-scrolling row. Below 640px the bar is one logo row plus that nav row, the role select and the "Données simulées" tag are hidden, and the labels on the live status and pause control become screen-reader only.

### Loss map (signature)
A schematic chart of Casablanca: sea with a faint hatch, warm land, a coast stroke, district cells, filled isobands under the isolines (yellow, then orange at 12, red at 16 and above), and the red loss front with barbs. Each isoline level carries one tabular value in its own colour, placed on the point of that level's rings (holes included), on land and clear of the frame, that lies farthest from every district label, then pulled toward the ring's centre (12px, or 22px from 16 % up) to clear the front's barbs. When an alert lands, its district's field swells, the isolines reshape over 900ms, and a ring pings out from the district in the alert's vigilance colour. The map sits in a 2px ink frame, with a legend row under it giving the thresholds, the front symbol, and a note that the map is schematic.

### Alert feed
A ruled list, not a stack of cards. Each row holds a score chip, the customer id link, the district, the elapsed time, a two-line reason and the row action. New alerts slide in from the left with a yellow wash that fades over 600ms. Rows already present on first render appear without the entrance, so server and client markup match. Hovering a row highlights its district on the map.

### Pipeline flow
A diagram in a 2px ink frame on panel white. Nodes are white with a 1.5px ink stroke, a 2px radius, an optional 7px colour band on top, condensed 20px titles and tabular counters. Streams are throughput bands: translucent strokes (38% opacity, round caps) whose width follows the flow, from about 2px for rejects to 6px and more for the busiest lanes, with the speed band widening as events per second rise. Each band ends in a chevron in its lane colour, and particles run along it while live. Lanes are coloured by path: data blue for speed, ink for batch, orange for rejects (dashed), gold for serving. An idle batch lane thins to a dashed 30% band with no chevron.

### Charts
Thin and printed. Gridlines in rule grey, axis text in slate muted 15px (doubled on phones, see Layout), injected energy as a 2.4px data-blue line, billed energy as a dashed ink line, and losses as an orange hatch. Anomalies are a red-hatched span with a red marker. Every chart has a figcaption legend with tabular values.

## Do's and Don'ts

### Do:
- **Do** open every screen with a condensed uppercase title on a 2px ink rule, and an "Émis le …" issue line when the content is live.
- **Do** separate work areas with rules, bands and whitespace (32px between areas, 2px ink rules around figure strips).
- **Do** use vigilance fills with ink text (white on red) for every state chip and count.
- **Do** mark "done" and "planned" with ink text on the 15% vigilance-green tint.
- **Do** set every changing figure in tabular numerals, and roll live counters to their new value (0.9s, expo-out).
- **Do** label synthetic figures in place ("valeurs simulées", "Données simulées"), in 12–13px muted text.
- **Do** keep a pause control in the masthead and let reduced motion collapse all animation. An entrance that starts hidden or at zero jumps straight to its end state, so nothing stays invisible.
- **Do** give every interactive element the 2px data-blue focus ring.

### Don't:
- **Don't** wrap sections in floating cards with shadows or large radii. The only shadow is the masthead's.
- **Don't** use green, orange or red for decoration or brand accent. Yellow is allowed only as a vigilance level or the "now" marker.
- **Don't** set small text (under 28px) in vigilance green on paper.
- **Don't** use a dark, neon control-room theme or a white SaaS card grid.
- **Don't** set sentences or table cells in Barlow Condensed.
- **Don't** animate anything that does not carry live state.
