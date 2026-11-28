# Quality and delivery evidence

Scientific validation, browser behavior, accessibility scans, spoken screen-reader use, deployment and lab performance are separate evidence states.

## Scientific and static checks observed locally

- Nine Rust authored correctness fixtures and twelve Python independent-corruption/analysis fixtures passed before real-query retrieval. Tests cover strict certificate boundaries, zero/tied scores, tail/final blocks, query weights and overflow, trace corruption, missing/extra policies, cohort mutation, timing types, development selection and zero denominators.
- Independent raw-CIFF validation passed 200 development and 800 held-out queries across eight policies and three repeats. It exhaustively reconstructs 100,000 document scores per query and all displayed trace fields. Counts and scope are preserved in `results/dev-validation.json` and `results/test-validation.json`.
- The separate scalar recount passed 8,000 case-policy rows, all timing medians, eight aggregate summaries, the fixed comparator, exact primary-target arithmetic and 6,000 query-paired bootstrap draws. Local reporting checked all 33 frozen files; public CI must explicitly report missing private inputs instead of claiming another raw-CIFF run.
- JS syntax, Python compilation and relevant unused-name checks passed. The built package has 89 unique DOM IDs, required editing infrastructure, 6,400 held-out policy measurements and eight actual trace cases. Static checks do not exercise browser interaction or assistive technology.
- Both standalone PNG figures were visually inspected. The policy-comparison panels were corrected to share their vertical axis so the same policy rows align. SVG exports come from the same Matplotlib figures; separate native SVG/browser inspection is not inferred from the PNG review.

## Native browser and accessibility review

The coordinator completed native in-app-browser review on 28 November 2026 at implementation `b10d99d81d086e339302948a5592d40dc7358358`. Actual CSS viewports were 1440, 768 and 390px; phone 200% and 250% text scaling, with all five disclosures expanded, retained 390px document width. An earlier attempted desktop resize that remained 1280px was not counted as 1440px evidence.

Native controls checked all eight trace selectors and policies, every table policy, filters, empty/reset states, search/pagination, range first/next/last, finite play/pause, jump, membership reveal, method/trace disclosures, keyboard table scrolling and pointer toolbar dragging. The additional owned DOM-event fixture checked 64 views, 640 returned IDs and scores, 1,728 numeric cells and all eight table policies. This matrix supplements native input, rather than pretending every programmatic dispatch is a physical interaction.

The actual exported query 327750/certificate JSON was opened and parsed (1,479 characters); the HTML download was read back as a 61,973-byte saved file. Real generated data and trace files were temporarily made unavailable: both HTTP 404 states and Retry paths worked, and both originals were restored. Source/edit review exercised the owned stylesheet, Apply through Ctrl+Enter, Cancel removing a temporary CSS proof, Back/Shift+Tab and working bindings afterward. All four editing header actions were reachable at phone 200%. Native drag snapped the utility toolbar to both corner boundaries.

Whole-document axe 4.10.3 scans used no node exclusions:

| State | Violations | Passing rules | Incomplete nodes |
|---|---:|---:|---|
| Desktop 1440/100% | 0 | 52 | None |
| Expanded phone 390/200% | 0 | 53 | 279 color-contrast nodes |
| Visible editing bar, phone 390/200% | 0 | 53 | 83 color-contrast nodes |
| Native source dialog, phone 390/200% | 0 | 20 | 1 color-contrast node |

The incomplete contrast nodes are unresolved automated checks, not passes. Seven declared core color pairs were separately measured in code and are recorded in `UI-SPEC.md`; they do not stand in for manual resolution of all incomplete nodes. Private raw reports, complete-document captures and viewport screenshots remain under ignored `website/qa/`.

The current UI skill, its app/visual critique routing, `ui-skills@0.2.4` accessibility and motion guidance, Clean Slop and Humanizer were applied to implementation and copy. `DESIGN.md` is the pre-build direction; `UI-SPEC.md` explicitly records the implemented contract retrospectively. Five saved native viewport/section renders and both standalone scientific PNGs were visually inspected. This is separate from the native interaction report.

Spoken VoiceOver/NVDA, print behavior, clipboard contents, every rich-text command and an OS-level reduced-motion setting were not verified. No automated scan or fragment-link activation closes those gaps. The skip link was observed fully offscreen when unfocused, visible within 390px when focused, and Enter navigated to #console; universal assistive-technology focus transfer is not inferred.

## Publication and performance

The public package passed an explicit 71-file scope/privacy/license/history review before publication. Source, private results/contact material, QA fixtures/screenshots and publication inventories remain excluded. Subsequent observed frontend and exported-figure repairs stayed within the reviewed files and preserved the scientific freeze and numerical results.

Repository: https://github.com/Harsh23Kashyap/postings-console · Site: https://harsh23kashyap.github.io/postings-console/

Runtime/figure implementation `3fff3e77eb928dd5ae31361c242171e1a29bdca4` passed [CI and Pages](https://github.com/Harsh23Kashyap/postings-console/actions/runs/46099347245). All 24 hosted files (1,412,156 bytes) matched the local build byte-for-byte. CI ran the recorded dated nightly's native correctness fixtures, the independent Python fixtures, public scalar recount, JS syntax and static package checks. Public CI explicitly skips the nine private frozen source/index/binary inputs; their separate local validation is retained.

Hosted Chrome confirmed the corrected one-block trace and the normal certificate trace. A correctly targeted actual 390px viewport passed at 200% and 250% text scale with 390px document width, matching large-text layout and both extra single-sample markers. An earlier background-tab viewport attempt stayed 1512px and is not phone evidence. Text was reset to 100%, the temporary override cleared, and default query/certificate restored at actual 1512px with matching document width. Both standalone SVG names were observed in hosted native AX after refreshing the older browser-cached versions; SVG geometry and PNG bytes are unchanged.

Official PageSpeed reports displayed 28 November 2026, 08:15:28 GMT+05:30, Lighthouse 13.6.0, for that implementation:

| Device | Performance | Accessibility | Best practices | SEO | FCP / LCP | TBT | CLS | Speed index |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| [Mobile](https://pagespeed.web.dev/analysis/https-harsh23kashyap-github-io-postings-console/utrwezfwiyo2udozzmex7i?form_factor=mobile) | 100 | 100 | 100 | 100 | 956 / 956 ms | 0 ms | 0 | 2,410 ms |
| [Desktop](https://pagespeed.web.dev/analysis/https-harsh23kashyap-github-io-postings-console/utrwezfwiyo2udozzmex7i?form_factor=desktop) | 100 | 100 | 100 | 100 | 278 / 278 ms | 0 ms | 0 | 486 ms |

The integer timings come from each report's visible calculator link. Both have no field/CrUX data and retain an estimated 91 KiB cache-lifetime advisory. Scores describe single lab sessions and do not resolve the earlier incomplete contrast checks or replace spoken assistive-technology testing. Initial pre-fix lab evidence is retained privately with its own implementation; no causal performance gain is inferred from the score difference. Later report-only commits preserve the tested runtime files rather than inheriting these scores for a new implementation.

## Repairs during native review

The initial private axe-fixture generator replaced every closing-body string, including one inside the source-editor export code. This broke fixture JavaScript; it did not establish an application accessibility finding. The generator now inserts before the final real body close only, limits the head insertion to its first close and has passed syntax checks for all twelve inline scripts across four complete-document fixtures. No initial axe pass is claimed.

Native review also found the fixed negative-offset skip link leaked into the viewport at actual 390px/200% text scaling because its wrapped height exceeded 100px. The fix uses its actual-height transform with bounded width and a normal focus position. Native retest passed the offscreen/focus geometry and Enter navigation; this does not prove universal assistive-technology focus transfer.

At phone 250%, a radio label's min-content width exceeded its available grid track. The label now permits wrapping/breaks with `min-width:0`. Review also found the application listened for `ui-font-scale` while the namespaced utility emitted `postings-font-scale`; the listener now matches, so the intended large-text single-column phone layout updates when the toolbar is used. Native 250% retest passed with 390px document width.

## Single-sample display repair after initial deployment

Hosted Chrome exposed a one-evaluated-block trace where line-only paths left the bound/tenth series without visible marks, alongside singular block-count wording. The chart now adds explicit single-sample markers while preserving the current ninth-score marker; all three explanatory labels use singular/plural counts. Targeted local Chrome verified query 327750 / alpha 0.25 with three visible markers, one-block text and unchanged 0/10 overlap, then the 202-block certificate case with no extra single-sample marks, unchanged 34,420 products and 10/10 overlap. This frontend-only change does not touch scientific files or numeric derivatives. The new deployment and targeted hosted retest passed; earlier PageSpeed results are retained privately as pre-fix evidence.

The standalone SVG exports were also visually inspected in hosted Chrome. Their original native AX trees exposed unnamed images. Generated root titles, descriptions and ARIA associations now provide figure names and numeric alternatives. Both names were observed through the native local AX tree; descriptions are verified as XML/ARIA metadata, not as spoken output. Removing only that metadata recovers the exact prior SVG bytes, and both PNG files remain byte-identical. Hosted native names and all-file byte equality passed after the final runtime deployment.
