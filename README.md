# Postings Console

[Interactive review](https://harsh23kashyap.github.io/postings-console/upgraded/)

[Open the console](https://harsh23kashyap.github.io/postings-console/) · [Repository](https://github.com/Harsh23Kashyap/postings-console)

A bounded learned-sparse retrieval study and interactive search replay, built around the native BMP index from Mallia, Suel and Tonellotto's [SIGIR 2024 paper](https://doi.org/10.1145/3626772.3657906).

The extension stops once nine current results are provably members of the exact top ten. It compares that certificate with exact search and six fixed-alpha controls on the same quantized scores, index and audited native driver. The guarantee concerns set membership, not relevance or answer correctness. This is an application of the paper's pruning mechanism on a genuine bounded index, with no claim of a new general algorithm or a reproduction of its full-corpus speedups.

## Study inputs

- Genuine first 100,000 internal BP-order documents from the authors' quantized uniCOIL-TILDE CIFF release: 27,646 terms and 10,600,966 retained postings. This prefix is not a representative corpus sample.
- A deterministic split of the released development queries: 200 for alpha selection, then 800 held out. These are local held-out units, not the dataset's hidden official test set.
- Block size 64, k 10, canonical score-descending/internal-document-ID-ascending ties and shared u32 accumulation. All arms pay for query preparation, block bounds, sorting, scoring and heap construction.
- Three native timing repeats per query, grouped before analysis. Timing is secondary and was measured on a shared Mac with known concurrent workload. Integer product counts are the primary cost measure.

The certificate saved 2.23% of mean integer products with no observed membership violation on 800 held-out queries; its prespecified 20% efficiency target was missed. The paired 95% interval is 1.92–2.57%. Read [FINDINGS.md](FINDINGS.md) for all controls, failures and timing limits.

[PROTOCOL.md](PROTOCOL.md) fixes the study and target before outcomes. [SOURCE_COVERAGE.md](SOURCE_COVERAGE.md) separates full paper/code reading, feasibility leads and exclusions. Source identities, rights and the capped acquisition are in [ACQUISITION_PLAN.md](ACQUISITION_PLAN.md) and [THIRD_PARTY.md](THIRD_PARTY.md).

## Reproduce locally

The public package contains owned code and numeric derivatives. It deliberately excludes the raw CIFF, query text/vectors, decoded postings and paper PDFs. Review the [MS MARCO notice](https://microsoft.github.io/msmarco/Notice.html) before acquiring the underlying release; the BMP code's Apache license does not grant unrestricted rights in the collection.

Install Python with NumPy from `requirements.txt`, Rust nightly 2026-08-29 (`rustup toolchain install nightly-2026-08-29 --profile minimal`) and the pinned BMP dependencies from `Cargo.lock`. The recorded run used the ARM-native nightly compiler identified in `results/freeze.json`; the upstream BMP ARM prefetch implementation needs nightly Rust. Original source checkout remains unchanged.


For the commands below, first use the isolated research checkout described in the [reproduction guide](presentation/REPRODUCING.md). This branch also contains maintained website and publishing changes.

```sh
python3 -m pip install -r requirements.txt
cargo +nightly-2026-08-29 build --release --bins
cargo +nightly-2026-08-29 test --locked --all-targets
python3 -m unittest discover -s tests -v
python3 scripts/validate_public.py
```

The public numerical checker independently recomputes the comparator, target and query-paired intervals from case derivatives. It cannot repeat raw-CIFF parity without the private inputs. The locally saved raw-data validation reports separately record exhaustive scoring and full per-step trace reconstruction.

For a fresh private reproduction, follow `ACQUISITION_PLAN.md`, then run the subsetter and native index builder, prepare the deterministic cohorts and create a new prospective freeze before retrieving. Preserve the released run instead of overwriting its freeze or outcomes. Development measurement and validation must precede `scripts/analyze.py choose`; commit its SHA-bound choice before held-out measurement. `bench` refuses an existing output and requires a prospective freeze.

Build the application after validation:

```sh
python3 website/build.py
python3 website/check.py
python3 -m http.server 8834 --directory website/dist
```

The application replays eight trace cases selected by cohort order, all eight policies and the complete 800-query held-out table. Its introductory cutaway is an authored explanation. Measured trace geometry, returned IDs/scores and work figures come from the validated numeric outputs. No live search or model inference runs in the browser.

Standalone numeric plots are in [figures](figures). Recreate them with `python3 -m pip install -r requirements-figures.txt` and `python3 website/figures.py`; reporting code was written after measurement and does not select a retrieval policy. [QUALITY.md](QUALITY.md) separates local checks, native QA, manual gaps and delivery.

## Attribution

Harsh Kashyap, . Original code is MIT licensed; upstream notices and font licenses retain their own terms. This independent study is not affiliated with or endorsed by the paper's authors.
