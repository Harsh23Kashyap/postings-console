"""Fetch exact public source objects with resumable progress and a hard footprint cap."""

import hashlib
import http.client
import json
from pathlib import Path
import shutil
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
REVISION = "b5378954a58cb1cc46019618451d6402cd65f8d6"
CAP = 10_000_000_000
FILES = [
    (
        "unicoil-tilde/ciff/bp-msmarco-passage-unicoil-quantized.ciff",
        "unicoil.ciff",
        6_003_296_238,
        "068d039f57a3ae31547a4ea107562c176d3cbdaf08ae0a079f2a5221db2537e2",
    ),
    (
        "unicoil-tilde/queries/dev.pisa",
        "dev.pisa",
        28_596_887,
        "e7fda1c3c476e60a926790a7be9cc9a1348cbf0adce91cf81b382de2c2b19eef",
    ),
]


def footprint():
    return sum(
        path.stat().st_size
        for folder in (ROOT / "source", ROOT / "data")
        if folder.exists()
        for path in folder.rglob("*")
        if path.is_file()
    )


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def acquire(source_path, filename, size, expected):
    folder = ROOT / "source/impacts"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / filename
    partial = target.with_suffix(target.suffix + ".part")
    if target.exists():
        if target.stat().st_size != size or digest(target) != expected:
            raise ValueError(
                "Existing source object does not match its frozen identity"
            )
        return {"path": source_path, "bytes": size, "sha256": expected, "reused": True}
    offset = partial.stat().st_size if partial.exists() else 0
    if offset > size or footprint() + size - offset > CAP:
        raise ValueError("Source/decoded footprint would exceed the fixed cap")
    if shutil.disk_usage(ROOT).free < 12_000_000_000:
        raise OSError("Less than 12 GB of free disk; preserve the partial intake")
    url = f"https://huggingface.co/datasets/pisa-engine/ciff-hub/resolve/{REVISION}/{source_path}"
    started = time.monotonic()
    last_report = started
    for attempt in range(6):
        offset = partial.stat().st_size if partial.exists() else 0
        if offset == size:
            break
        headers = {"Range": f"bytes={offset}-"} if offset else {}
        try:
            with urllib.request.urlopen(
                urllib.request.Request(url, headers=headers), timeout=60
            ) as response:
                if offset and (
                    response.status != 206
                    or not response.headers.get("Content-Range", "").startswith(
                        f"bytes {offset}-"
                    )
                ):
                    raise ValueError("Server did not honor the exact range resume")
                remaining = response.headers.get("Content-Length")
                if remaining is not None and int(remaining) != size - offset:
                    raise ValueError(
                        "Source content length does not match the pinned object"
                    )
                with partial.open("ab") as stream:
                    while chunk := response.read(8 * 1024 * 1024):
                        if offset + len(chunk) > size:
                            raise ValueError("Response exceeded the pinned source size")
                        stream.write(chunk)
                        offset += len(chunk)
                        now = time.monotonic()
                        if now - last_report >= 20:
                            print(
                                json.dumps(
                                    {
                                        "file": filename,
                                        "bytes": offset,
                                        "total": size,
                                        "percent": round(100 * offset / size, 2),
                                        "elapsed_seconds": round(now - started),
                                    }
                                ),
                                flush=True,
                            )
                            last_report = now
            if offset != size:
                raise EOFError("Incomplete source response; partial progress retained")
            break
        except (
            urllib.error.URLError,
            TimeoutError,
            EOFError,
            ConnectionError,
            http.client.IncompleteRead,
        ) as error:
            print(
                json.dumps(
                    {
                        "file": filename,
                        "retry": attempt + 1,
                        "error_type": type(error).__name__,
                        "bytes_retained": partial.stat().st_size
                        if partial.exists()
                        else 0,
                    }
                ),
                flush=True,
            )
            if attempt == 5:
                raise RuntimeError(
                    "Source intake stopped after six resumable attempts"
                ) from None
            time.sleep(min(30, 5 * (attempt + 1)))
    if partial.stat().st_size != size or digest(partial) != expected:
        raise ValueError("Source hash/size mismatch; partial object retained")
    partial.rename(target)
    record = {
        "path": source_path,
        "url": url,
        "bytes": size,
        "sha256": expected,
        "reused": False,
    }
    print(
        json.dumps({"verified": filename, "bytes": size, "sha256": expected}),
        flush=True,
    )
    return record


if __name__ == "__main__":
    records = [acquire(*entry) for entry in FILES]
    (ROOT / "source/intake-manifest.json").write_text(
        json.dumps(
            {
                "revision": REVISION,
                "files": records,
                "source_and_decoded_cap_bytes": CAP,
            },
            indent=2,
        )
        + "\n"
    )
