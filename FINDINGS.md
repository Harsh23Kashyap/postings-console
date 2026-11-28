# Findings

The nine-of-ten certificate preserved at least 90% exact-set overlap on all 800 held-out queries, but saved only **2.23%** of mean integer products. Its prespecified 20% efficiency target was **missed**. The paired 95% bootstrap interval for the product reduction is 1.92% to 2.57%, conditional on this fixed cohort and development choice.

This is a bounded extension of the native BMP artifact, not a reproduction of the paper's full-corpus timings or a claim of a new general retrieval algorithm. Set membership is distinct from relevance and answer correctness.

## What actually ran

- The immutable 6,003,296,238-byte quantized uniCOIL-TILDE release passed its expected SHA-256. The source parser validated all 8,841,823 document records and 27,646 posting lists. The genuine first 100,000 BP-order documents retained 10,600,966 postings; the resulting native index is 83,648,300 bytes, with 64-document blocks.
- Query IDs were hash-ordered before outcomes: 200 development, then 800 held out, from the released official development file. All 1,000 projected query vectors are distinct and nonempty; no query was replaced using an outcome.
- All eight policies share the same audited u32 driver, index, query-weight preparation, block sorting, tie key and counters. The alpha controls are paper-style policies in this shared driver. They are not the paper's historical executable or headline results.
- Prospective 33-file freeze at `5ebf5a8`; independent development validation then fixed alpha 1.00 in `c65d4c9` before held-out measurement. Every tested alpha below 1.00 failed the every-query 90% development eligibility condition. This conservative comparator is identical to exact search in arithmetic work and returned results.
- Three timing repeats per query, with rotated policy order and one untimed full warm-up. Trace extraction happened only after all timed repeats. Repeat observations remain grouped by query.

## All held-out policies

| Policy | Mean total products | Mean overlap | Minimum overlap | Queries below 90% | Median request ms | p95 request ms |
|---|---:|---:|---:|---:|---:|---:|
| exact | 22,019.69 | 100.000% | 100% | 0 | 0.389 | 3.984 |
| alpha-0.25 | 10,380.84 | 19.600% | 0% | 790 | 0.130 | 0.289 |
| alpha-0.50 | 10,712.67 | 34.825% | 0% | 777 | 0.136 | 0.377 |
| alpha-0.75 | 12,969.26 | 67.775% | 0% | 601 | 0.180 | 0.905 |
| alpha-0.90 | 17,210.15 | 91.625% | 10% | 167 | 0.263 | 2.388 |
| alpha-0.95 | 19,397.22 | 97.062% | 30% | 43 | 0.302 | 2.521 |
| alpha-1.00 | 22,019.69 | 100.000% | 100% | 0 | 0.358 | 3.664 |
| certificate-90 | 21,529.25 | 99.375% | 90% | 0 | 0.343 | 3.249 |

Overlap uses the canonical exact top-ten set as its denominator, including score ties. No relevance judgments are used. Request time is each query's median of three native observations, followed by cohort quantiles.

The certificate returned all ten exact members on 750 queries and nine on 50; its mean overlap was 99.375%, with a 90% minimum and zero certificate violations. It gave no product saving on 198/800 queries. Those cases remain in every denominator and in the application table. There were no zero-positive-scoring queries in this fixed cohort.

The certificate reduced mean scoring products from 11,805.48 to 11,315.04, but every policy also paid 10,214.205 mean bound products. That shared bound cost is one reason a modest scoring improvement becomes only a 2.23% total-product reduction. Products are an arithmetic proxy: sorting, heap operations, allocation and checking are separately present in native latency.

## Latency and its limits

The certificate's observed reduction in mean per-query median latency was 8.06%, with a paired 95% interval of -5.00% to 19.80%. The interval crosses zero, so this run does not establish a reliable latency improvement.

These are warm resident-index observations on an Apple M4 Pro shared Mac, not an isolated serving benchmark. An unrelated CPU development replay was already running before the freeze; a brief unrelated MPS preflight also occurred in the surrounding work session and finished before held-out timing. Ordinary desktop/browser/filesystem activity continued. The coordinator deferred new heavy jobs during the held-out phase. The three cyclic policy-order shifts do not fully balance all eight positions, so timing-order effects are another limitation. No exact resource-contention trace was collected. `results/run-context.json` records this boundary, compiler, hardware and file timestamps; those timestamps bound serialization rather than precisely timestamping the timed loops.

## Validation and application

The independent Python scorer reads the retained CIFF, exhaustively scores all 100,000 documents for each selected query, checks canonical exact hits and every returned integer score, and reconstructs each policy's stopping point, counters and all six displayed trace fields. It also enforces full source-derived cohort identities/order, exact ordered query/policy/repeat signatures, required trace presence and finite nonnegative integer timing fields. Development: 48,534 checks; held-out: 166,590 checks; both passed. Standard-library sort-comparison counts are checked for nonnegative integer type and repeat consistency, not independently recounted.

The separate public numerical checker recomputed 8,000 case-policy rows, all three timings per row, all eight policy summaries, development choice, primary integer target and 6,000 paired bootstrap draws. It does not repeat raw-CIFF parity in public CI; locally preserved dev/test validation reports document that separate check.

The Postings Console replays eight trace cases chosen by cohort order, across all eight policies. It displays actual block bounds, ninth/tenth thresholds, returned IDs/scores, exact-membership reveal, per-query work and the full 800-query held-out table. Its block-stack introduction is an authored explanation, clearly labeled separately from measurements. Standalone policy/trace figures are generated from the same validated numeric derivatives.

## Generalization boundaries

The 100k prefix is genuine but intentionally bounded and BP-ordered; it is not a representative random corpus. There is no full-collection relevance metric, new neural model, hidden official-test score, paper-Xeon speedup comparison, production deployment or novelty claim. The source-level single/final-block diagnostics use authored fixtures and do not establish an error in the historical paper executable. The certificate's logical guarantee is conditional on the checked integer scoring and upper-bound assumptions.

Frontend/audit/deployment evidence is reported separately in `QUALITY.md`; scientific validation does not imply spoken screen-reader completion. Raw CIFF, query vectors/text, decoded postings, source PDFs and private QA remain outside the public package. Codex assisted with implementation, analysis and design.
