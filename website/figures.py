"""Export standalone figures from the validated numeric results."""

import json
import re
from xml.sax.saxutils import escape
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "figures"
LABELS = {
    "exact": "Exact BMP",
    "alpha-0.25": "Alpha 0.25",
    "alpha-0.50": "Alpha 0.50",
    "alpha-0.75": "Alpha 0.75",
    "alpha-0.90": "Alpha 0.90",
    "alpha-0.95": "Alpha 0.95",
    "alpha-1.00": "Alpha 1.00",
    "certificate-90": "Certificate 90%",
}


def save(figure, name, title, description):
    figure.savefig(OUTPUT / f"{name}.svg", bbox_inches="tight", metadata={"Date": None})
    svg_path = OUTPUT / f"{name}.svg"
    svg = svg_path.read_text()
    opening = re.search(r"<svg\b[^>]*>", svg)
    if opening is None:
        raise ValueError("Exported figure has no SVG root")
    root = (
        opening.group(0)[:-1]
        + ' role="img" aria-labelledby="plot-title" aria-describedby="plot-description">'
    )
    labels = f'<title id="plot-title">{escape(title)}</title><desc id="plot-description">{escape(description)}</desc>'
    svg_path.write_text(svg[: opening.start()] + root + labels + svg[opening.end() :])
    figure.savefig(OUTPUT / f"{name}.png", dpi=150, bbox_inches="tight")
    plt.close(figure)


def main():
    if not json.loads((ROOT / "results/test-validation.json").read_text())["passed"]:
        raise ValueError("Independent raw-data validation must precede figures")
    summary = json.loads((ROOT / "results/summary.json").read_text())
    metrics = summary["metrics"]
    OUTPUT.mkdir(exist_ok=True)
    plt.rcParams.update(
        {
            "font.size": 11,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.labelcolor": "#273638",
            "text.color": "#273638",
            "svg.hashsalt": "postings-console-v1",
        }
    )
    fig, (cost, quality) = plt.subplots(
        1, 2, figsize=(12, 5.8), sharey=True, gridspec_kw={"width_ratios": [1.4, 1]}
    )
    labels = [LABELS[row["policy"]] for row in metrics]
    y = list(range(len(metrics)))
    bounds = [row["mean_bound_products"] for row in metrics]
    scoring = [row["mean_scoring_products"] for row in metrics]
    cost.barh(y, bounds, color="#d4dfe1", edgecolor="#758b92", label="Bound products")
    cost.barh(y, scoring, left=bounds, color="#6d3042", label="Scoring products")
    cost.set_yticks(y, labels)
    cost.invert_yaxis()
    cost.set_xlabel("Mean integer products per query")
    cost.xaxis.set_major_formatter(ticker.EngFormatter(sep=""))
    cost.set_title("Measured arithmetic work", loc="left", weight="bold")
    cost.legend(frameon=False, loc="upper left", bbox_to_anchor=(0, -0.15), ncols=2)
    quality.hlines(
        y,
        [row["minimum_overlap"] * 100 for row in metrics],
        [row["mean_overlap"] * 100 for row in metrics],
        color="#758b92",
    )
    quality.scatter(
        [row["mean_overlap"] * 100 for row in metrics],
        y,
        color="#6d3042",
        marker="o",
        label="Mean",
    )
    quality.scatter(
        [row["minimum_overlap"] * 100 for row in metrics],
        y,
        facecolors="white",
        edgecolors="#273638",
        marker="s",
        label="Minimum",
    )
    quality.tick_params(axis="y", labelleft=False)
    quality.set_xlim(
        min(85, min(row["minimum_overlap"] for row in metrics) * 100 - 3), 102
    )
    quality.axvline(90, color="#536367", linestyle="--", linewidth=1)
    quality.set_xlabel("Exact top-ten set overlap (%)")
    quality.set_title("Mean and worst query", loc="left", weight="bold")
    quality.legend(frameon=False, loc="upper left", bbox_to_anchor=(0, -0.15), ncols=2)
    fig.suptitle(
        "Same index, scores and driver; eight stopping policies",
        x=0.125,
        ha="left",
        fontsize=16,
        weight="bold",
    )
    fig.text(
        0.125,
        -0.04,
        "800 fixed held-out queries · genuine 100k BP-order prefix · overlap is not relevance",
        fontsize=10,
    )
    fig.subplots_adjust(top=0.87, wspace=0.2, bottom=0.22)
    description = (
        "800 fixed held-out queries on a genuine 100,000-document prefix. Left: mean integer products, split into bound and scoring work. Right: mean and minimum exact top-ten set overlap; dashed threshold 90%. "
        + " ".join(
            f"{LABELS[row['policy']]}: {row['mean_total_products']:,.2f} products, mean overlap {100 * row['mean_overlap']:.3f}%, minimum {100 * row['minimum_overlap']:.0f}%."
            for row in metrics
        )
        + " Set overlap is not relevance or answer correctness."
    )
    save(
        fig,
        "policy-comparison",
        "Eight stopping policies: arithmetic work and exact-set overlap",
        description,
    )

    manifest = json.loads((ROOT / "results/cohort-manifest.json").read_text())
    query = manifest["cohorts"]["test"][0]["query_id"]
    traces = json.loads((ROOT / "results/test-traces.json").read_text())
    by_policy = {
        row["policy"]: row["blocks"] for row in traces if row["query_id"] == query
    }
    trace = by_policy["exact"]
    steps = list(range(1, len(trace) + 1))
    fig, ax = plt.subplots(figsize=(11, 5.6))
    ax.plot(
        steps,
        [row["next_bound"] if row["next_bound"] is not None else 0 for row in trace],
        label="Next unseen upper bound",
        color="#536367",
        linewidth=1.6,
    )
    ax.plot(
        steps,
        [row["ninth_score"] for row in trace],
        label="Ninth current score",
        color="#6d3042",
        linewidth=1.8,
    )
    ax.plot(
        steps,
        [row["kth_score"] for row in trace],
        label="Tenth current score",
        color="#758b92",
        linewidth=1.3,
        linestyle="--",
    )
    selected = summary["selected_alpha"]
    stops = [
        ("certificate-90", "#6d3042", 0.93),
        (selected, "#536367", 0.83),
        ("exact", "#273638", 0.73),
    ]
    for policy, color, height in stops:
        stop = len(by_policy[policy])
        ax.axvline(stop, color=color, linewidth=1, linestyle=":")
        ax.text(
            stop,
            height,
            f" {LABELS[policy]}: {stop}",
            transform=ax.get_xaxis_transform(),
            color=color,
            va="top",
            fontsize=9,
        )
    ax.set_xlabel("Evaluated blocks (not elapsed time)")
    ax.set_ylabel("Integer score / upper bound")
    ax.set_title(
        f"Query {query}: first held-out trace in frozen order",
        loc="left",
        weight="bold",
        fontsize=15,
    )
    ax.legend(
        frameon=False, loc="upper left", bbox_to_anchor=(0, -0.16), ncols=3, fontsize=10
    )
    fig.text(
        0.125,
        -0.04,
        "Actual independently reconstructed trace · no query text/vector redistribution · strict stopping inequalities",
        fontsize=10,
    )
    fig.subplots_adjust(bottom=0.23)
    certificate_step = len(by_policy["certificate-90"])
    point = trace[certificate_step - 1]
    description = (
        f"Query {query}, the first held-out trace selected by frozen hash order. Horizontal: evaluated blocks, not elapsed time. Vertical: integer score and upper bound. "
        f"Certificate stop: {certificate_step} blocks; {LABELS[selected]}: {len(by_policy[selected])}; exact: {len(trace)}. "
        f"At the certificate stop the ninth current score is {point['ninth_score']}, above the next unseen bound {point['next_bound']}. "
        "The bound and ninth/tenth-score curves are actual independently reconstructed measurements. The guarantee concerns exact-set membership, not relevance."
    )
    save(
        fig,
        "first-held-out-trace",
        f"Query {query}: recorded block bounds and ninth/tenth scores",
        description,
    )
    print(
        json.dumps(
            {
                "figures": 4,
                "trace_query": query,
                "scope": "standalone numeric figures; no browser or visual-audit claim",
            }
        )
    )


if __name__ == "__main__":
    main()
