"""Recount numerical derivatives without importing the scorer or analysis producer."""

import hashlib
import json
import math
from pathlib import Path
import statistics
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
POLICIES = (
    "exact",
    "alpha-0.25",
    "alpha-0.50",
    "alpha-0.75",
    "alpha-0.90",
    "alpha-0.95",
    "alpha-1.00",
    "certificate-90",
)


def read(name):
    return json.loads((ROOT / "results" / name).read_text())


def compare(actual, expected):
    if isinstance(expected, dict):
        assert set(actual) == set(expected), "Changed object keys"
        for key in expected:
            compare(actual[key], expected[key])
    elif isinstance(expected, list):
        assert len(actual) == len(expected), "Changed sequence length"
        for a, b in zip(actual, expected, strict=True):
            compare(a, b)
    elif isinstance(expected, float):
        assert type(actual) in (int, float) and math.isfinite(actual)
        assert math.isclose(actual, expected, rel_tol=1e-12, abs_tol=1e-8), (
            actual,
            expected,
        )
    else:
        assert type(actual) is type(expected) and actual == expected, (actual, expected)


def quantile(values, fraction):
    ordered = sorted(values)
    position = fraction * (len(ordered) - 1)
    lower, upper = math.floor(position), math.ceil(position)
    return ordered[lower] + (position - lower) * (ordered[upper] - ordered[lower])


def cases(split, expected_ids):
    grouped = {policy: {} for policy in POLICIES}
    for row in read(f"{split}-cases.json"):
        assert row["split"] == split and row["policy"] in grouped
        assert row["query_id"] not in grouped[row["policy"]]
        assert len(row["hits"]) == 10 and len(row["elapsed_ns"]) == 3
        assert all(type(value) is int and value >= 0 for value in row["elapsed_ns"])
        assert row["median_elapsed_ns"] == statistics.median(row["elapsed_ns"])
        assert row["total_products"] == row["bound_products"] + row["scoring_products"]
        assert 0 <= row["overlap"] <= 1 and 0 <= row["certified_members"] <= 10
        grouped[row["policy"]][row["query_id"]] = row
    assert all(set(part) == set(expected_ids) for part in grouped.values())
    for query_id in expected_ids:
        exact = grouped["exact"][query_id]
        assert exact["overlap"] == 1
        truth = {hit["document"] for hit in exact["hits"]}
        for part in grouped.values():
            row = part[query_id]
            assert (
                row["overlap"]
                == len({hit["document"] for hit in row["hits"]} & truth) / 10
            )
    return grouped


def interval(left, right):
    assert len(left) == len(right) == 800
    rng = np.random.default_rng(20261128)
    differences, reductions = [], []
    for _ in range(2000):
        indices = rng.integers(0, 800, 800)
        a = sum(left[int(i)] for i in indices) / 800
        b = sum(right[int(i)] for i in indices) / 800
        differences.append(a - b)
        reductions.append((b - a) / b if b else None)
    undefined = sum(value is None for value in reductions)
    return {
        "paired_mean_difference": float(
            statistics.mean(a - b for a, b in zip(left, right, strict=True))
        ),
        "difference_95": [quantile(differences, 0.025), quantile(differences, 0.975)],
        "relative_reduction": 1 - statistics.mean(left) / statistics.mean(right)
        if statistics.mean(right)
        else None,
        "relative_reduction_95": None
        if undefined
        else [quantile(reductions, 0.025), quantile(reductions, 0.975)],
        "undefined_relative_bootstrap_draws": undefined,
        "resamples": 2000,
        "seed": 20261128,
        "unit": "query, with measurement repeats grouped",
    }


def main():
    frozen_checked, private_skipped = 0, []
    for row in read("freeze.json")["files"]:
        path = ROOT / row["path"]
        if not path.exists() and row["path"].startswith(("source/", "data/")):
            private_skipped.append(row["path"])
            continue
        assert path.stat().st_size == row["bytes"]
        with path.open("rb") as stream:
            assert hashlib.file_digest(stream, "sha256").hexdigest() == row["sha256"], (
                row["path"]
            )
        frozen_checked += 1
    manifest = read("cohort-manifest.json")
    ids = {
        split: [row["query_id"] for row in manifest["cohorts"][split]]
        for split in ("dev", "test")
    }
    assert (
        len(ids["dev"]) == 200
        and len(ids["test"]) == 800
        and not set(ids["dev"]) & set(ids["test"])
    )
    dev, test = cases("dev", ids["dev"]), cases("test", ids["test"])
    choice = read("development-choice.json")
    candidates = []
    for policy in POLICIES:
        if policy.startswith("alpha-"):
            rows = list(dev[policy].values())
            candidates.append(
                {
                    "policy": policy,
                    "minimum_overlap": min(row["overlap"] for row in rows),
                    "all_queries_at_least_90_percent": all(
                        row["overlap"] >= 0.9 for row in rows
                    ),
                    "mean_products": float(
                        statistics.mean(row["total_products"] for row in rows)
                    ),
                }
            )
    compare(choice["candidates"], candidates)
    eligible = [row for row in candidates if row["all_queries_at_least_90_percent"]]
    selected = min(
        eligible,
        key=lambda row: (row["mean_products"], -float(row["policy"].split("-")[1])),
    )["policy"]
    assert choice["selected_policy"] == selected
    assert (
        choice["development_cases_sha256"]
        == hashlib.sha256((ROOT / "results/dev-cases.json").read_bytes()).hexdigest()
    )
    expected_choice, _ = (
        (ROOT / "results/development-choice.sha256").read_text().split("  ", 1)
    )
    assert (
        expected_choice
        == hashlib.sha256(
            (ROOT / "results/development-choice.json").read_bytes()
        ).hexdigest()
    )
    summary = read("summary.json")
    assert summary["selected_alpha"] == selected and summary["held_out_queries"] == 800
    query_ids = sorted(ids["test"])
    metrics = []
    for policy in POLICIES:
        rows = [test[policy][query_id] for query_id in query_ids]
        durations = [row["median_elapsed_ns"] / 1e6 for row in rows]
        metrics.append(
            {
                "policy": policy,
                "queries": 800,
                "mean_overlap": float(statistics.mean(row["overlap"] for row in rows)),
                "minimum_overlap": min(row["overlap"] for row in rows),
                "below_90_percent": sum(row["overlap"] < 0.9 for row in rows),
                "mean_total_products": float(
                    statistics.mean(row["total_products"] for row in rows)
                ),
                "mean_bound_products": float(
                    statistics.mean(row["bound_products"] for row in rows)
                ),
                "mean_scoring_products": float(
                    statistics.mean(row["scoring_products"] for row in rows)
                ),
                "mean_blocks_scored": float(
                    statistics.mean(row["blocks_scored"] for row in rows)
                ),
                "mean_documents_scored": float(
                    statistics.mean(row["documents_scored"] for row in rows)
                ),
                "median_query_latency_ms": quantile(durations, 0.5),
                "p95_query_latency_ms": quantile(durations, 0.95),
                "mean_query_latency_ms": float(statistics.mean(durations)),
            }
        )
    compare(summary["metrics"], metrics)

    def values(policy, key):
        return [test[policy][query_id][key] for query_id in query_ids]

    exact = interval(
        values("certificate-90", "total_products"), values("exact", "total_products")
    )
    alpha = interval(
        values("certificate-90", "total_products"), values(selected, "total_products")
    )
    latency = interval(
        values("certificate-90", "median_elapsed_ns"),
        values("exact", "median_elapsed_ns"),
    )
    violation = sum(row["overlap"] < 0.9 for row in test["certificate-90"].values())
    denominator = sum(values("exact", "total_products"))
    conditions = {
        "zero_certificate_violations": violation == 0,
        "at_least_20_percent_fewer_mean_products_vs_exact": denominator > 0
        and 5 * sum(values("certificate-90", "total_products")) <= 4 * denominator,
    }
    compare(
        summary["primary"],
        {
            "status": "inconclusive"
            if denominator == 0
            else "met"
            if all(conditions.values())
            else "missed",
            "conditions": conditions,
            "certificate_violations": violation,
            "vs_exact": exact,
            "vs_development_selected_alpha": alpha,
        },
    )
    compare(summary["latency_vs_exact_ns"], latency)
    assert summary["zero_positive_queries"] == sum(
        row["positive_documents"] == 0 for row in test["exact"].values()
    )
    for split in ("dev", "test"):
        validation = read(f"{split}-validation.json")
        assert (
            validation["passed"]
            and validation["queries"] == len(ids[split])
            and validation["policies"] == 8
        )
    print(
        json.dumps(
            {
                "status": "passed",
                "case_policy_rows": 8000,
                "measurement_repeats_per_row": 3,
                "policy_summaries": 8,
                "paired_bootstrap_draws_recounted": 6000,
                "frozen_files_checked": frozen_checked,
                "private_frozen_files_absent": private_skipped,
                "raw_CIFF_parity": "separate locally preserved dev/test validation; not repeated by this public numerical recount",
            }
        )
    )


if __name__ == "__main__":
    main()
