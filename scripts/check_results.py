"""Independent CIFF/exhaustive scorer and policy recount; does not import the Rust engine."""

from collections import Counter, defaultdict
import argparse
import hashlib
import json
from pathlib import Path
import statistics
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
ALPHAS = {
    "alpha-0.25": (25, 100),
    "alpha-0.50": (50, 100),
    "alpha-0.75": (75, 100),
    "alpha-0.90": (90, 100),
    "alpha-0.95": (95, 100),
    "alpha-1.00": (1, 1),
}
POLICIES = ["exact", *ALPHAS, "certificate-90"]
BLOCK_SIZE = 64
DOCUMENTS = 100_000
QUERY_SHA256 = "e7fda1c3c476e60a926790a7be9cc9a1348cbf0adce91cf81b382de2c2b19eef"


def equal_typed(actual, expected):
    if type(actual) is not type(expected):
        raise AssertionError("Changed value type")
    if isinstance(expected, dict):
        if actual.keys() != expected.keys():
            raise AssertionError("Changed object keys")
        for key in expected:
            equal_typed(actual[key], expected[key])
    elif isinstance(expected, list):
        if len(actual) != len(expected):
            raise AssertionError("Changed sequence length")
        for a, b in zip(actual, expected, strict=True):
            equal_typed(a, b)
    elif actual != expected:
        raise AssertionError("Changed value")


def load_queries(split, root=ROOT, source_sha=QUERY_SHA256):
    body = (root / "source/impacts/dev.pisa").read_bytes()
    if hashlib.sha256(body).hexdigest() != source_sha:
        raise AssertionError("Changed pinned source query object")
    source = {}
    lengths = []
    for line in body.decode().splitlines():
        query_id, separator, query = line.partition(":")
        query_id = query_id.strip()
        if not separator or not query_id or query_id in source:
            raise AssertionError("Malformed/duplicate source query ID")
        source[query_id] = query
        lengths.append(len(query.split()))

    def key(query_id):
        return hashlib.sha256(("torsten-suel-bmp-v1:" + query_id).encode()).hexdigest()

    ordered = sorted(source, key=key)
    if len(ordered) < 1000:
        raise AssertionError("Missing frozen query cohort")
    cohorts = {"dev": ordered[:200], "test": ordered[200:1000]}
    expected_manifest = {
        "namespace": "torsten-suel-bmp-v1",
        "total_source_queries": len(source),
        "source_query_sha256": source_sha,
        "source_token_range": [min(lengths), max(lengths)],
        "cohorts": {
            name: [
                {"query_id": query_id, "split_hash": key(query_id)} for query_id in ids
            ]
            for name, ids in cohorts.items()
        },
    }
    equal_typed(
        json.loads((root / "results/cohort-manifest.json").read_text()),
        expected_manifest,
    )
    queries = []
    for name, ids in cohorts.items():
        rows = [
            json.loads(line)
            for line in (root / f"data/queries-{name}.jsonl").read_text().splitlines()
        ]
        expected = [{"id": query_id, "query": source[query_id]} for query_id in ids]
        equal_typed(rows, expected)
        if name == split:
            queries = rows
    return queries


def group_records(rows, queries):
    expected = [
        (repeat, query["id"], POLICIES[(offset + repeat) % len(POLICIES)])
        for repeat in range(3)
        for query in queries
        for offset in range(len(POLICIES))
    ]
    signature = []
    grouped = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if set(row) != {"query_id", "repeat", "policy", "elapsed_ns", "outcome"}:
            raise AssertionError("Changed measured record schema")
        if type(row["elapsed_ns"]) is not int or not 0 <= row["elapsed_ns"] < 2**128:
            raise AssertionError("Timing must be a finite nonnegative u128 integer")
        if (
            type(row["repeat"]) is not int
            or type(row["query_id"]) is not str
            or type(row["policy"]) is not str
        ):
            raise AssertionError("Changed record identity types")
        signature.append((row["repeat"], row["query_id"], row["policy"]))
        grouped[row["query_id"]][row["policy"]].append(row)
    equal_typed(signature, expected)
    if any(set(part) != set(POLICIES) for part in grouped.values()):
        raise AssertionError("Missing/extra policy key")
    return grouped


def integer(raw, position):
    value = 0
    for shift in range(0, 70, 7):
        if position >= len(raw):
            raise ValueError("Truncated protobuf integer")
        byte = raw[position]
        position += 1
        if shift == 63 and byte > 1:
            raise ValueError("Protobuf integer overflow")
        value |= (byte & 127) << shift
        if byte < 128:
            return value, position
    raise ValueError("Unterminated protobuf integer")


def fields(raw):
    position = 0
    while position < len(raw):
        key, position = integer(raw, position)
        kind, field = key & 7, key >> 3
        if kind == 0:
            value, position = integer(raw, position)
        elif kind in (1, 5):
            length = 8 if kind == 1 else 4
            value = raw[position : position + length]
            position += length
        elif kind == 2:
            length, position = integer(raw, position)
            value = raw[position : position + length]
            if len(value) != length:
                raise ValueError("Truncated protobuf field")
            position += length
        else:
            raise ValueError("Unsupported protobuf wire type")
        if position > len(raw):
            raise ValueError("Truncated fixed field")
        yield field, value


def frame(stream):
    length = 0
    for shift in range(0, 70, 7):
        raw = stream.read(1)
        if not raw:
            raise EOFError("Truncated CIFF frame")
        byte = raw[0]
        length |= (byte & 127) << shift
        if byte < 128:
            break
    else:
        raise ValueError("Malformed CIFF frame length")
    if length > 512 * 1024 * 1024:
        raise ValueError("CIFF frame outside memory cap")
    raw = stream.read(length)
    if len(raw) != length:
        raise EOFError("Truncated CIFF message")
    return raw


def load_postings(path):
    vocabulary = {}
    total = 0
    with path.open("rb") as stream:
        header = dict(fields(frame(stream)))
        if header[1] != 1 or header[3] != DOCUMENTS:
            raise ValueError("Unexpected bounded CIFF header")
        for _ in range(header[2]):
            term, ids, impacts, document = None, [], [], 0
            for field, value in fields(frame(stream)):
                if field == 1:
                    term = value.decode()
                elif field == 4:
                    posting = dict(fields(value))
                    document += posting.get(1, 0)
                    impact = posting.get(2, 0)
                    if (
                        not 0 <= document < DOCUMENTS
                        or not 0 <= impact <= 255
                        or ids
                        and document <= ids[-1]
                    ):
                        raise ValueError("Invalid retained posting")
                    ids.append(document)
                    impacts.append(impact)
            if term is None or term in vocabulary:
                raise ValueError("Missing or duplicate vocabulary term")
            vocabulary[term] = (
                np.array(ids, dtype=np.uint32),
                np.array(impacts, dtype=np.uint32),
            )
            total += len(ids)
        for document in range(DOCUMENTS):
            record = dict(fields(frame(stream)))
            if record.get(1, 0) != document:
                raise ValueError("Retained document records out of order")
        if stream.read(1):
            raise ValueError("Unexpected trailing CIFF data")
    return vocabulary, total


def weights(text):
    counts = Counter(text.split())
    maximum = max(counts.values(), default=0)
    return {
        term: ((count * 32 + maximum - 1) // maximum if maximum > 32 else count)
        for term, count in counts.items()
    }


def exhaustive_and_bounds(text, vocabulary):
    scores = np.zeros(DOCUMENTS, dtype=np.uint32)
    blocks = (DOCUMENTS + BLOCK_SIZE - 1) // BLOCK_SIZE
    bounds = np.zeros(blocks, dtype=np.uint32)
    products = np.zeros(blocks, dtype=np.uint64)
    matched = 0
    for term, weight in weights(text).items():
        if term not in vocabulary:
            continue
        matched += 1
        ids, impacts = vocabulary[term]
        scores[ids] += impacts * weight
        block_ids = ids // BLOCK_SIZE
        maxima = np.zeros(blocks, dtype=np.uint32)
        np.maximum.at(maxima, block_ids, impacts)
        bounds += maxima * weight
        products += np.bincount(block_ids, minlength=blocks).astype(np.uint64)
    return scores, bounds, products, matched


def replay(scores, bounds, products, matched):
    order = np.lexsort((np.arange(len(bounds)), -bounds.astype(np.int64)))
    current, outcomes, steps = [], {}, []
    cumulative_products = 0
    documents_scored = 0
    truth_ids = np.lexsort((np.arange(DOCUMENTS), -scores.astype(np.int64)))[:10]
    truth = [
        {"document": int(document), "score": int(scores[document])}
        for document in truth_ids
    ]
    truth_set = set(map(int, truth_ids))
    for step, raw_block in enumerate(order):
        block = int(raw_block)
        ids = range(block * BLOCK_SIZE, min((block + 1) * BLOCK_SIZE, DOCUMENTS))
        current = sorted(
            current + [(-int(scores[document]), document) for document in ids]
        )[:10]
        cumulative_products += int(products[block])
        documents_scored += min(BLOCK_SIZE, DOCUMENTS - block * BLOCK_SIZE)
        unseen = int(bounds[order[step + 1]]) if step + 1 < len(order) else None
        kth, ninth = -current[-1][0], -current[-2][0]
        steps.append(
            {
                "block": block,
                "bound": int(bounds[block]),
                "next_bound": unseen,
                "kth_score": kth,
                "ninth_score": ninth,
                "scoring_products": int(products[block]),
            }
        )
        for policy in POLICIES:
            if policy in outcomes:
                continue
            if policy == "certificate-90":
                stop = unseen is None or ninth > unseen
            else:
                numerator, denominator = ALPHAS.get(policy, (1, 1))
                stop = unseen is None or kth * denominator > unseen * numerator
            if stop:
                hits = [
                    {"document": document, "score": -negative}
                    for negative, document in current
                ]
                overlap = len({hit["document"] for hit in hits} & truth_set) / 10
                outcomes[policy] = {
                    "hits": hits,
                    "overlap": overlap,
                    "next_bound": unseen,
                    "certified_members": 10
                    if unseen is None
                    else sum(hit["score"] > unseen for hit in hits),
                    "trace": list(steps),
                    "counters": {
                        "bound_products": matched * len(bounds),
                        "scoring_products": cumulative_products,
                        "blocks_scored": step + 1,
                        "documents_scored": documents_scored,
                        "threshold_checks": step + 1 if unseen is not None else step,
                    },
                }
        if len(outcomes) == len(POLICIES):
            break
    if (
        outcomes["exact"]["hits"] != truth
        or outcomes["certificate-90"]["overlap"] < 0.9
    ):
        raise AssertionError("Independent exact/certificate invariant failed")
    return outcomes, int(np.count_nonzero(scores))


def check_outcome(actual, expected, trace_required):
    if set(actual) != {"hits", "counters", "next_bound", "certified_members", "trace"}:
        raise AssertionError("Changed outcome schema")
    for key in ("hits", "next_bound", "certified_members"):
        equal_typed(actual[key], expected[key])
    if set(actual["counters"]) != set(expected["counters"]) | {"ordering_comparisons"}:
        raise AssertionError("Changed work-counter schema")
    comparisons = actual["counters"]["ordering_comparisons"]
    if type(comparisons) is not int or comparisons < 0:
        raise AssertionError("Invalid standard-library ordering comparison counter")
    for key, value in expected["counters"].items():
        equal_typed(actual["counters"][key], value)
    equal_typed(actual["trace"], expected["trace"] if trace_required else [])


def check_split(split):
    vocabulary, postings = load_postings(ROOT / "data/prefix.ciff")
    queries = load_queries(split)
    path = ROOT / f"results/private/{split}-native.jsonl"
    with path.open() as stream:
        records = group_records([json.loads(line) for line in stream], queries)
    output, traces = [], []
    checks = 0
    for number, query in enumerate(queries):
        scores, bounds, products, matched = exhaustive_and_bounds(
            query["query"], vocabulary
        )
        expected, positives = replay(scores, bounds, products, matched)
        for policy in POLICIES:
            measured = records[query["id"]][policy]
            if len(measured) != 3 or {row["repeat"] for row in measured} != {0, 1, 2}:
                raise AssertionError("Measurement repeat mismatch")
            for record in measured:
                actual, target = record["outcome"], expected[policy]
                trace_required = record["repeat"] == 0 and number < 4
                check_outcome(actual, target, trace_required)
                equal_typed(actual["counters"], measured[0]["outcome"]["counters"])
                checks += 3 + len(target["counters"]) + len(actual["trace"]) * 6
                if trace_required:
                    traced = actual["trace"]
                    traces.append(
                        {
                            "query_id": query["id"],
                            "split": split,
                            "policy": policy,
                            "blocks": traced,
                        }
                    )
            counters = measured[0]["outcome"]["counters"]
            output.append(
                {
                    "query_id": query["id"],
                    "split": split,
                    "policy": policy,
                    "overlap": expected[policy]["overlap"],
                    "hits": expected[policy]["hits"],
                    "positive_documents": positives,
                    "matched_query_terms": matched,
                    "certified_members": expected[policy]["certified_members"],
                    "next_bound": expected[policy]["next_bound"],
                    **counters,
                    "total_products": counters["bound_products"]
                    + counters["scoring_products"],
                    "elapsed_ns": [
                        record["elapsed_ns"]
                        for record in sorted(measured, key=lambda row: row["repeat"])
                    ],
                    "median_elapsed_ns": statistics.median(
                        record["elapsed_ns"] for record in measured
                    ),
                }
            )
        if number % 25 == 0:
            print(
                json.dumps({"split": split, "independent_queries_checked": number + 1}),
                flush=True,
            )
    target = ROOT / f"results/{split}-cases.json"
    target.write_text(json.dumps(output, separators=(",", ":")) + "\n")
    (ROOT / f"results/{split}-traces.json").write_text(
        json.dumps(traces, separators=(",", ":")) + "\n"
    )
    report = {
        "split": split,
        "queries": len(queries),
        "policies": len(POLICIES),
        "measurement_repeats": 3,
        "independent_checks": checks,
        "retained_postings": postings,
        "vocabulary": len(vocabulary),
        "trace_validation": "all six per-step fields and required presence independently reconstructed",
        "ordering_counter_scope": "nonnegative integer and identical across repeats; standard-library sort comparisons are not independently recounted",
        "cohort_validation": "full immutable source query hash, all 1000 split identities/order/content and ordered measurement signatures",
        "measured_file_sha256": hashlib.file_digest(
            path.open("rb"), "sha256"
        ).hexdigest(),
        "passed": True,
    }
    (ROOT / f"results/{split}-validation.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )
    print(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("split", choices=["dev", "test"])
    check_split(parser.parse_args().split)
