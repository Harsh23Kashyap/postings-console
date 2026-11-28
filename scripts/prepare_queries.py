"""Freeze query identities and local cohorts without performing any retrieval."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def cohort_key(query_id):
    return hashlib.sha256(f"torsten-suel-bmp-v1:{query_id}".encode()).hexdigest()


def main():
    source = ROOT / "source/impacts/dev.pisa"
    records = {}
    minimum_tokens, maximum_tokens = None, 0
    for line in source.read_text().splitlines():
        query_id, separator, query = line.partition(":")
        query_id = query_id.strip()
        if not separator or not query_id or query_id in records:
            raise ValueError("Malformed source query or duplicate ID")
        tokens = len(query.split())
        minimum_tokens = (
            tokens if minimum_tokens is None else min(minimum_tokens, tokens)
        )
        maximum_tokens = max(maximum_tokens, tokens)
        records[query_id] = query
    ordered = sorted(records, key=cohort_key)
    if len(ordered) < 1000:
        raise ValueError("Fewer than the frozen 1000 unique source queries")
    folder = ROOT / "data"
    folder.mkdir(exist_ok=True)
    manifest = {
        "namespace": "torsten-suel-bmp-v1",
        "total_source_queries": len(records),
        "source_query_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "source_token_range": [minimum_tokens, maximum_tokens],
        "cohorts": {},
    }
    for split, ids in (("dev", ordered[:200]), ("test", ordered[200:1000])):
        target = folder / f"queries-{split}.jsonl"
        if target.exists():
            raise ValueError("Refuse to silently replace a cohort file")
        target.write_text(
            "".join(
                json.dumps({"id": query_id, "query": records[query_id]}) + "\n"
                for query_id in ids
            )
        )
        manifest["cohorts"][split] = [
            {"query_id": query_id, "split_hash": cohort_key(query_id)}
            for query_id in ids
        ]
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results/cohort-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )
    print(
        json.dumps(
            {
                "source_queries": len(records),
                "development": 200,
                "held_out": 800,
                "token_range": manifest["source_token_range"],
            }
        )
    )


if __name__ == "__main__":
    main()
