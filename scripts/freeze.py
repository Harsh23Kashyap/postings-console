"""Record and verify the prospective scientific implementation and input identities."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "results/freeze.json"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify():
    record = json.loads(TARGET.read_text())
    for item in record["files"]:
        path = ROOT / item["path"]
        if path.stat().st_size != item["bytes"] or sha(path) != item["sha256"]:
            raise ValueError("Changed frozen file: " + item["path"])
    return len(record["files"])


def create():
    if TARGET.exists() or any((ROOT / "results/private").glob("*-native.jsonl")):
        raise ValueError(
            "Refuse to replace the prospective freeze or freeze after outcomes"
        )
    paths = [
        ROOT / name
        for name in [
            "PROTOCOL.md",
            "ACQUISITION_PLAN.md",
            "Cargo.toml",
            "Cargo.lock",
            "requirements.txt",
            "results/cohort-manifest.json",
            "results/source-prefix.json",
            "results/index-metadata.json",
            "results/input-preflight.json",
            "source/impacts/unicoil.ciff",
            "source/impacts/dev.pisa",
            "data/prefix.ciff",
            "data/prefix.bmp",
            "data/queries-dev.jsonl",
            "data/queries-test.jsonl",
        ]
    ]
    paths += [
        ROOT / "data/build/release" / name
        for name in ("bench", "subset", "build_index")
    ]
    scientific = (
        "acquire_source.py",
        "prepare_queries.py",
        "check_results.py",
        "analyze.py",
        "validate_public.py",
        "freeze.py",
    )
    paths += sorted((ROOT / "src").rglob("*.rs")) + [
        ROOT / "scripts" / name for name in scientific
    ]
    paths += sorted((ROOT / "tests").glob("*.py"))
    files = [
        {
            "path": path.relative_to(ROOT).as_posix(),
            "bytes": path.stat().st_size,
            "sha256": sha(path),
        }
        for path in paths
    ]
    record = {
        "frozen_at_utc": datetime.now(timezone.utc).isoformat(),
        "files": files,
        "rustc": subprocess.check_output(
            ["rustc", "+nightly", "--version", "--verbose"], text=True
        ),
        "scope": "frozen before real-query retrieval outcomes; authored diagnostics are separate",
    }
    TARGET.write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps({"frozen_files": len(files), "manifest_sha256": sha(TARGET)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["create", "verify"])
    args = parser.parse_args()
    create() if args.action == "create" else print(
        json.dumps({"verified_files": verify()})
    )
