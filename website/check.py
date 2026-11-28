"""Static package checks; browser interaction and assistive-technology audits are separate."""

from collections import Counter
from html.parser import HTMLParser
import json
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent


class Structure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.remote_assets = []
        self.hash_links = []

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag in {"script", "img", "link"}:
            address = attrs.get("src", attrs.get("href", ""))
            if address.startswith(("https:", "http:", "//")):
                self.remote_assets.append(address)
        if tag == "a" and attrs.get("href", "").startswith("#"):
            self.hash_links.append(attrs["href"][1:])
        if tag == "svg":
            assert "viewbox" in attrs, "SVG without a viewBox"
        assert not any("var(" in attrs.get(key, "") for key in ("fill", "stroke")), (
            "CSS variable in an SVG presentation attribute"
        )


def main():
    folder = HERE / "dist"
    html = (folder / "index.html").read_text()
    parser = Structure()
    parser.feed(html)
    assert not [name for name, count in Counter(parser.ids).items() if count > 1]
    assert {
        "ui-content",
        "ui-page-styles",
        "ui-toolbar",
        "ui-edit-bar",
        "ui-editor-modal",
    } <= set(parser.ids)
    assert all(name in parser.ids for name in parser.hash_links)
    assert not parser.remote_assets, parser.remote_assets
    assert not any(
        marker in html
        for marker in ("__STYLES__", "__EDITOR__", "__CUTAWAY__", "__REPO_URL__")
    )
    assert not re.search(
        r"/Users/|/home/|file://|github_pat_|ghp_[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}",
        html,
    )
    data = json.loads((folder / "data.json").read_text())
    assert (
        len(data["cases"]) == 800 and len({row["id"] for row in data["cases"]}) == 800
    )
    assert len(data["policies"]) == 8 and len(data["trace_cases"]) == 8
    for row in data["cases"]:
        assert set(row["measurements"]) == set(data["policies"])
    for row in data["trace_cases"]:
        trace = json.loads((folder / row["file"]).read_text())
        assert trace["id"] == row["id"] and trace["split"] == row["split"]
        assert set(trace["policies"]) == set(data["policies"])
        for policy in data["policies"]:
            assert len(trace["policies"][policy]["hits"]) == 10
            assert trace["policies"][policy]["blocks_scored"] <= len(trace["trace"])
    print(
        json.dumps(
            {
                "status": "passed",
                "unique_DOM_ids": len(parser.ids),
                "held_out_queries": 800,
                "trace_cases": 8,
                "policy_measurements": 6400,
                "scope": "static package integrity; not a browser, screen-reader or performance result",
            }
        )
    )


if __name__ == "__main__":
    main()
