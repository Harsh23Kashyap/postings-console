# UI Design Contract — Postings Console

**Retrospective record, 28 November 2026.** `DESIGN.md` preceded the build. This file was written after implementation and scientific outcomes, during native QA; it is not a pretend prospective agreement. It records the implemented baseline using the current UI skill's `references/ui-spec-contract.md` and Normal theme. The owner authorized assumptions and distinct expressive motion; no new user sign-off is implied.

## Design system and sources

| Property | Implemented decision |
|---|---|
| Tool / component library | Owned static HTML, CSS and plain JavaScript; no external component package |
| Component inventory | Native buttons, selects, radios, range, fieldsets, details, tables and dialog; no package import inventory applies |
| Icons / diagrams | Custom inline SVG; an authored block-stack cutaway and actual numeric trace figures |
| Fonts | Chivo display + Commissioner body, self-hosted variable WOFF2; OFL/provenance retained |
| Direction | Cool daylight search console; asymmetric hero and console; one bound skyline and ten-result tray as its signature |
| Dependencies | Main page uses no CDN or remote asset; Matplotlib 3.11.1 exports optional standalone scientific figures |

## Spacing and type

Spacing uses 4/8/16/24/32/48/64px, with 12px compact data spacing. SVG coordinates and data-driven chart widths are graphic geometry, not spacing tokens. Major sections use generous separation; data tables retain controlled density. Control corners 6px and console 12px establish hierarchy.

| Role | Implemented font / base size | Weight / line height |
|---|---|---|
| Body | Commissioner 16px | 400 / 1.6 |
| Controls / labels | Commissioner 14px | 400–600 / about 1.3–1.6 |
| Data captions | Commissioner 13px | 400 / about 1.4–1.6 |
| Data values | Commissioner 25px | 700 / about 1.15–1.6 |
| Small headings | Chivo 20px | 700 / 1.15 |
| Section headings | Chivo responsive 28–40px | 700 / 1.15 |
| Display | Chivo responsive 42–64px, phone 42px | 700 / 1.02 |

All main type multiplies by `--font-scale`; large-text layouts reflow instead of shrinking the requested scale. Display spacing is−0.025em; body measure caps near 70ch. Utility/source editing infrastructure is separately inspected at phone 200%; its compact controls must remain reachable.

## Color roles

The 60/30/10 composition is an intended visual allocation, not measured pixel coverage: ice paper `#edf2f3` dominates, chalk `#fbfcfc` supplies secondary instrument surfaces, and oxide-plum `#6d3042` is reserved for selected policy, certificate/ninth-score marks, current-step indicator, focus and primary-action emphasis. Pale alloy `#d4dfe1` distinguishes bound work; graphite `#273638` and muted `#536367` carry text. Input edges use `#758b92`; subtle structural dividers may use `#a5b6bb`. No destructive application action exists.

Measured static color pairs use the WCAG sRGB formula, not a PNG estimate:

| Pair | Colors | Contrast |
|---|---|---:|
| Ink on paper | `#273638` / `#edf2f3` | 11.13:1 |
| Muted text on paper | `#536367` / `#edf2f3` | 5.55:1 |
| Ink on surface | `#273638` / `#fbfcfc` | 12.23:1 |
| Muted text on surface | `#536367` / `#fbfcfc` | 6.10:1 |
| On-accent text | `#fbfcfc` / `#6d3042` | 9.50:1 |
| Control edge on surface | `#758b92` / `#fbfcfc` | 3.48:1 |
| Focus ring on paper | `#6d3042` / `#edf2f3` | 8.64:1 |

Pale data fills have explicit borders/labels and numeric alternatives. Decorative grid lines are not an encoding of individual data values. Chart geometry, dashed/solid lines and explicit text supplement color.

## Copy and states

| Surface | Contract |
|---|---|
| Main CTA | “Inspect a recorded search” |
| Empty table | “No query matches these filters.” → “Show all held-out queries” |
| Loading | “Loading verified numeric results…” or selected-trace status; affected controls disabled |
| Data/trace error | Explain unavailable saved results and provide the actual Retry route; preserve study files |
| Populated | Eight real frozen-order trace cases, eight policies and all 800 held-out query rows |
| Partial | Zero/one/many filtered rows retain truthful counts; exhausted bounds explicitly say Exhausted; no synthetic replacement |
| Overflow | Long IDs/labels wrap; tables scroll inside labeled focusable regions; phone/tablet/text scaling checked natively |
| Success | JSON export acknowledgement is separate from verified downloaded contents; status announcements avoid every playback frame |
| Destructive confirmation | Not applicable: no data deletion, submission, payment or message-sending action |

## Motion, editing and evidence boundary

One finite authored introduction/replay and user-controlled compressed block playback; no automatic chart-value counting or continuous reading-time reveal. Respect reduced-motion media and persistent Motion off. The fine-pointer cursor settles and stops; no background work is claimed as a meaningful loading animation.

Keep `<main id="ui-content">`, `#ui-toolbar`, `#ui-edit-bar` and native `#ui-editor-modal`. Own stylesheet lookup targets `#ui-page-styles`. Both action groups wrap; utility buttons retain 44px targets and visible nonshrinking SVGs. Apply/Cancel must restore working application bindings.

Native 1440/768/390 plus phone 200%/250%, all controls, actual download/retry, whole-document axe and implementation-dated PageSpeed are evidence gates recorded in `QUALITY.md`. This contract does not itself assert they passed. No spoken VoiceOver/NVDA, clipboard readback, print or every rich-text command claim follows from static code or axe.
