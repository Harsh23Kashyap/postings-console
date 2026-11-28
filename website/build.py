"""Assemble the research replay from owned assets and validated numeric outputs."""

import argparse
import json
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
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
REPOSITORY = "https://github.com/Harsh23Kashyap/postings-console"


def read(name):
    return json.loads((ROOT / "results" / name).read_text())


def write(path, value):
    path.write_text(json.dumps(value, separators=(",", ":"), allow_nan=False) + "\n")


def cutaway():
    parts = [
        '<svg viewBox="0 0 560 350" aria-hidden="true"><defs><linearGradient id="cut-metal" x2="0" y2="1"><stop stop-color="#d4dfe1"/><stop offset="1" stop-color="#a5b6bb"/></linearGradient><clipPath id="cut-window"><rect x="36" y="16" width="488" height="284" rx="6"/></clipPath></defs>',
        '<path d="M20 300h520M20 310h520M44 320v8m472-8v8" fill="none" stroke="#758b92" stroke-width="2"/><g clip-path="url(#cut-window)">',
        '<g class="cut-slide">',
    ]
    heights = [210, 194, 183, 170, 153, 136, 124, 111, 100, 88, 76, 64, 53, 45]
    for i, height in enumerate(heights):
        x = 40 + 37 * i
        parts.append(
            f'<g><rect x="{x}" y="{294 - height}" width="26" height="{height}" fill="url(#cut-metal)" stroke="#758b92"/><path d="M{x + 5} {300 - height}h16m-16 8h16m-16 8h16" stroke="#edf2f3" stroke-width="2"/><circle cx="{x + 13}" cy="286" r="3" fill="#536367"/></g>'
        )
    parts.append(
        '</g><g class="cut-line"><path d="M36 132h488" stroke="#6d3042" stroke-width="3" stroke-dasharray="6 6"/><path d="M36 132v-18m488 18v-18" stroke="#6d3042" stroke-width="2"/></g></g>'
    )
    for i in range(10):
        x = 56 + i * 44
        parts.append(
            f'<rect x="{x}" y="12" width="32" height="28" rx="3" fill="{"#6d3042" if i < 9 else "#edf2f3"}" stroke="#6d3042"/><path d="M{x + 8} 26h16" stroke="{"#fbfcfc" if i < 9 else "#6d3042"}" stroke-width="2"/>'
        )
    parts.append("</svg>")
    return "".join(parts)


def build(preview=False):
    destination = HERE / "dist"
    if destination.exists():
        shutil.rmtree(destination)
    destination.mkdir()
    shutil.copytree(HERE / "fonts", destination / "fonts")
    for name in ("app.js", "favicon.svg"):
        shutil.copyfile(HERE / name, destination / name)
    html = (HERE / "template.html").read_text()
    html = html.replace("__STYLES__", (HERE / "styles.css").read_text()).replace(
        "__EDITOR__", (HERE / "editor.html").read_text()
    )
    html = html.replace("__CUTAWAY__", cutaway()).replace("__REPO_URL__", REPOSITORY)
    (destination / "index.html").write_text(html)
    if preview:
        print(
            "Built the static/loading preview; no numeric results were invented or copied into it."
        )
        return
    shutil.copytree(ROOT / "figures", destination / "figures")
    summary = read("summary.json")
    manifest = read("cohort-manifest.json")
    all_cases = {split: read(f"{split}-cases.json") for split in ("dev", "test")}
    by_case = {}
    for split, rows in all_cases.items():
        validation = read(f"{split}-validation.json")
        if not validation["passed"]:
            raise ValueError("Local raw-data validation is not complete")
        for row in rows:
            by_case.setdefault((split, row["query_id"]), {})[row["policy"]] = row
    cases = []
    for witness in manifest["cohorts"]["test"]:
        query_id = witness["query_id"]
        policies = by_case[("test", query_id)]
        if set(policies) != set(POLICIES):
            raise ValueError("Incomplete case/policy numerical outputs")
        cases.append(
            {
                "id": query_id,
                "matched_terms": policies["exact"]["matched_query_terms"],
                "positive_documents": policies["exact"]["positive_documents"],
                "measurements": {
                    policy: {
                        key: policies[policy][key]
                        for key in (
                            "total_products",
                            "overlap",
                            "blocks_scored",
                            "median_elapsed_ns",
                        )
                    }
                    for policy in POLICIES
                },
            }
        )
    trace_cases = []
    folder = destination / "traces"
    folder.mkdir()
    for split in ("dev", "test"):
        traces = read(f"{split}-traces.json")
        lookup = {(row["query_id"], row["policy"]): row["blocks"] for row in traces}
        for position, witness in enumerate(manifest["cohorts"][split][:4], 1):
            query_id = witness["query_id"]
            policies = by_case[(split, query_id)]
            complete = lookup[(query_id, "exact")]
            for policy in POLICIES:
                count = policies[policy]["blocks_scored"]
                if complete[:count] != lookup[(query_id, policy)]:
                    raise ValueError(
                        "Policy traces do not share the independently checked exact prefix"
                    )
            filename = f"traces/{split}-{position:02}.json"
            write(
                destination / filename,
                {
                    "id": query_id,
                    "split": split,
                    "matched_terms": policies["exact"]["matched_query_terms"],
                    "positive_documents": policies["exact"]["positive_documents"],
                    "policies": policies,
                    "trace": complete,
                },
            )
            trace_cases.append({"id": query_id, "split": split, "file": filename})
    write(
        destination / "data.json",
        {
            "repository": REPOSITORY,
            "summary": summary,
            "policies": POLICIES,
            "cases": cases,
            "trace_cases": trace_cases,
        },
    )
    print(
        json.dumps(
            {
                "held_out_queries": len(cases),
                "trace_cases": len(trace_cases),
                "public_numeric_bytes": (destination / "data.json").stat().st_size,
                "primary_status": summary["primary"]["status"],
            }
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    build(parser.parse_args().preview)
