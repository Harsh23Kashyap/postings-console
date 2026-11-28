"""Development-only alpha selection and the prespecified held-out summaries."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
POLICIES = [
    "exact",
    "alpha-0.25",
    "alpha-0.50",
    "alpha-0.75",
    "alpha-0.90",
    "alpha-0.95",
    "alpha-1.00",
    "certificate-90",
]


def read(name):
    return json.loads((ROOT / "results" / name).read_text())


def save(name, value):
    (ROOT / "results" / name).write_text(
        json.dumps(value, indent=2, allow_nan=False) + "\n"
    )


def group(rows):
    result = {policy: {} for policy in POLICIES}
    for row in rows:
        if row["query_id"] in result[row["policy"]]:
            raise ValueError("Repeated query/policy result")
        result[row["policy"]][row["query_id"]] = row
    ids = set(result["exact"])
    if not ids or any(set(part) != ids for part in result.values()):
        raise ValueError("Incomplete paired policy cohort")
    return result


def choose():
    target = ROOT / "results/development-choice.json"
    if target.exists() or (ROOT / "results/private/test-native.jsonl").exists():
        raise ValueError(
            "Preserve an existing choice; selection must precede held-out measurement"
        )
    rows = read("dev-cases.json")
    grouped = group(rows)
    if len(grouped["exact"]) != 200 or not read("dev-validation.json")["passed"]:
        raise ValueError("Development validation/count prerequisite failed")
    choices = []
    for policy in POLICIES:
        if not policy.startswith("alpha-"):
            continue
        part = list(grouped[policy].values())
        choices.append(
            {
                "policy": policy,
                "minimum_overlap": min(row["overlap"] for row in part),
                "all_queries_at_least_90_percent": all(
                    row["overlap"] >= 0.9 for row in part
                ),
                "mean_products": float(
                    np.mean([row["total_products"] for row in part])
                ),
            }
        )
    eligible = [row for row in choices if row["all_queries_at_least_90_percent"]]
    selected = min(
        eligible,
        key=lambda row: (row["mean_products"], -float(row["policy"].split("-")[1])),
    )
    value = {
        "selected_policy": selected["policy"],
        "development_queries": 200,
        "candidates": choices,
        "rule": "fewest mean total products among alpha controls with at least 90% overlap on every development query; larger alpha breaks ties",
        "chosen_at_utc": datetime.now(timezone.utc).isoformat(),
        "development_cases_sha256": hashlib.sha256(
            (ROOT / "results/dev-cases.json").read_bytes()
        ).hexdigest(),
    }
    save("development-choice.json", value)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (ROOT / "results/development-choice.sha256").write_text(
        digest + "  results/development-choice.json\n"
    )
    print(
        json.dumps(
            {"selected_policy": selected["policy"], "frozen_choice_sha256": digest}
        )
    )


def paired_interval(left, right, seed=20261128):
    left, right = np.asarray(left, dtype=float), np.asarray(right, dtype=float)
    if left.shape != right.shape or len(left) != 800:
        raise ValueError("Primary intervals require 800 paired queries")
    rng = np.random.default_rng(seed)
    absolute, relative = [], []
    for _ in range(2000):
        indices = rng.integers(0, len(left), len(left))
        a, b = float(np.mean(left[indices])), float(np.mean(right[indices]))
        absolute.append(a - b)
        relative.append((b - a) / b if b else None)
    undefined = sum(value is None for value in relative)
    return {
        "paired_mean_difference": float(np.mean(left - right)),
        "difference_95": np.quantile(
            absolute, [0.025, 0.975], method="linear"
        ).tolist(),
        "relative_reduction": float(1 - np.mean(left) / np.mean(right))
        if np.mean(right)
        else None,
        "relative_reduction_95": None
        if undefined
        else np.quantile(relative, [0.025, 0.975], method="linear").tolist(),
        "undefined_relative_bootstrap_draws": undefined,
        "resamples": 2000,
        "seed": seed,
        "unit": "query, with measurement repeats grouped",
    }


def summarize():
    expected, path = (
        (ROOT / "results/development-choice.sha256").read_text().strip().split("  ", 1)
    )
    if hashlib.sha256((ROOT / path).read_bytes()).hexdigest() != expected:
        raise ValueError("Development-selected comparator changed")
    selected = read("development-choice.json")["selected_policy"]
    rows = read("test-cases.json")
    grouped = group(rows)
    if len(grouped["exact"]) != 800 or not read("test-validation.json")["passed"]:
        raise ValueError("Held-out validation/count prerequisite failed")
    ids = sorted(grouped["exact"])
    metrics = []
    for policy in POLICIES:
        part = [grouped[policy][query_id] for query_id in ids]
        metrics.append(
            {
                "policy": policy,
                "queries": len(part),
                "mean_overlap": float(np.mean([row["overlap"] for row in part])),
                "minimum_overlap": min(row["overlap"] for row in part),
                "below_90_percent": sum(row["overlap"] < 0.9 for row in part),
                "mean_total_products": float(
                    np.mean([row["total_products"] for row in part])
                ),
                "mean_bound_products": float(
                    np.mean([row["bound_products"] for row in part])
                ),
                "mean_scoring_products": float(
                    np.mean([row["scoring_products"] for row in part])
                ),
                "mean_blocks_scored": float(
                    np.mean([row["blocks_scored"] for row in part])
                ),
                "mean_documents_scored": float(
                    np.mean([row["documents_scored"] for row in part])
                ),
                "median_query_latency_ms": float(
                    np.quantile([row["median_elapsed_ns"] / 1e6 for row in part], 0.5)
                ),
                "p95_query_latency_ms": float(
                    np.quantile([row["median_elapsed_ns"] / 1e6 for row in part], 0.95)
                ),
                "mean_query_latency_ms": float(
                    np.mean([row["median_elapsed_ns"] / 1e6 for row in part])
                ),
            }
        )

    def values(policy, field):
        return [grouped[policy][query_id][field] for query_id in ids]

    exact_comparison = paired_interval(
        values("certificate-90", "total_products"), values("exact", "total_products")
    )
    alpha_comparison = paired_interval(
        values("certificate-90", "total_products"), values(selected, "total_products")
    )
    latency_comparison = paired_interval(
        values("certificate-90", "median_elapsed_ns"),
        values("exact", "median_elapsed_ns"),
    )
    violations = sum(row["overlap"] < 0.9 for row in grouped["certificate-90"].values())
    reduction = exact_comparison["relative_reduction"]
    exact_total = sum(values("exact", "total_products"))
    certificate_total = sum(values("certificate-90", "total_products"))
    conditions = {
        "zero_certificate_violations": violations == 0,
        "at_least_20_percent_fewer_mean_products_vs_exact": exact_total > 0
        and certificate_total * 5 <= exact_total * 4,
    }
    primary = {
        "status": "inconclusive"
        if reduction is None
        else "met"
        if all(conditions.values())
        else "missed",
        "conditions": conditions,
        "certificate_violations": violations,
        "vs_exact": exact_comparison,
        "vs_development_selected_alpha": alpha_comparison,
    }
    summary = {
        "primary": primary,
        "selected_alpha": selected,
        "held_out_queries": 800,
        "development_queries": 200,
        "documents": 100000,
        "block_size": 64,
        "k": 10,
        "certificate_members": 9,
        "metrics": metrics,
        "latency_vs_exact_ns": latency_comparison,
        "zero_positive_queries": sum(
            row["positive_documents"] == 0 for row in grouped["exact"].values()
        ),
        "machine": {
            "platform": platform.platform(),
            "architecture": platform.machine(),
        },
        "timing_scope": "single-thread native resident-index requests; all query preparation, bounds, ordering, scoring, heap and output construction included; shared Mac with uncontrolled background work",
        "quality_scope": "exact-set overlap on the genuine 100k BP-order prefix, not relevance or full-corpus paper performance",
        "bootstrap_scope": "query-paired percentile intervals conditional on this fixed local cohort and fitted development choice",
    }
    save("summary.json", summary)
    print(json.dumps(primary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["choose", "summarize"])
    args = parser.parse_args()
    choose() if args.action == "choose" else summarize()
