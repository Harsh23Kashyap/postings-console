# Quality and delivery evidence

Scientific validation, browser behavior, accessibility scans, spoken screen-reader use, deployment and lab performance are separate evidence states.

## Scientific and static checks observed locally

- Nine Rust authored correctness fixtures and twelve Python independent-corruption/analysis fixtures passed before real-query retrieval. Tests cover strict certificate boundaries, zero/tied scores, tail/final blocks, query weights and overflow, trace corruption, missing/extra policies, cohort mutation, timing types, development selection and zero denominators.
- Independent raw-CIFF validation passed 200 development and 800 held-out queries across eight policies and three repeats. It exhaustively reconstructs 100,000 document scores per query and all displayed trace fields. Counts and scope are preserved in `results/dev-validation.json` and `results/test-validation.json`.
- The separate scalar recount passed 8,000 case-policy rows, all timing medians, eight aggregate summaries, the fixed comparator, exact primary-target arithmetic and 6,000 query-paired bootstrap draws. Local reporting checked all 33 frozen files; public CI must explicitly report missing private inputs instead of claiming another raw-CIFF run.
- JS syntax, Python compilation and relevant unused-name checks passed. The built package has 89 unique DOM IDs, required editing infrastructure, 6,400 held-out policy measurements and eight actual trace cases. Static checks do not exercise browser interaction or assistive technology.
- Both standalone PNG figures were visually inspected. The policy-comparison panels were corrected to share their vertical axis so the same policy rows align. SVG exports come from the same Matplotlib figures; separate native SVG/browser inspection is not inferred from the PNG review.

## Native browser and accessibility review

Pending at this draft: the coordinator's native 1440/768/390 review, phone 200%/250% text scaling, all query/policy/filter/replay/export/editor controls, actual 404/retry recovery, whole-document axe default/edit/source scans and saved screenshots. Private fixtures preserve the complete document and do not exclude extension-injected nodes; extension findings, contrast-incomplete nodes and application violations must be reported separately.

The current UI skill, its app/visual critique routing, `ui-skills@0.2.4` accessibility and motion guidance, Clean Slop and Humanizer were applied to implementation and copy. That is process evidence, not a final rendered visual grade. The design uses self-hosted Chivo/Commissioner, actual trace geometry, native form controls, labeled regions, visible focus, status announcements, finite user-controlled playback and a motion switch. Its authored cutaway remains separate from the real-data replay.

Spoken VoiceOver/NVDA, print behavior, clipboard readback, every rich-text command and an OS-level reduced-motion setting remain unverified unless recorded below after actual use. An automated axe scan cannot close those gaps.

## Publication and performance

Pending: explicit per-file privacy/license review, public repository, exact-head CI/Pages deployment, hosted-byte equality and official PageSpeed mobile/desktop. No email is sent by any research or QA action.

Implementation and performance observations will identify their actual commit and date; later frontend fixes do not retroactively inherit an older PageSpeed score.

## Repairs during native review

The initial private axe-fixture generator replaced every closing-body string, including one inside the source-editor export code. This broke fixture JavaScript; it did not establish an application accessibility finding. The generator now inserts before the final real body close only, limits the head insertion to its first close and has passed syntax checks for all twelve inline scripts across four complete-document fixtures. No initial axe pass is claimed.

Native review also found the fixed negative-offset skip link leaked into the viewport at actual 390px/200% text scaling because its wrapped height exceeded 100px. The fix uses its actual-height transform with bounded width and a normal focus position. Native retest is pending; a working fragment link alone does not prove universal assistive-technology focus transfer.

At phone 250%, a radio label's min-content width exceeded its available grid track. The label now permits wrapping/breaks with `min-width:0`. Review also found the application listened for `ui-font-scale` while the namespaced utility emitted `postings-font-scale`; the listener now matches, so the intended large-text single-column phone layout updates when the toolbar is used. Native 250% retest is pending.
