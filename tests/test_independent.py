import importlib.util
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np

PATH = Path(__file__).resolve().parents[1] / "scripts/check_results.py"
SPEC = importlib.util.spec_from_file_location("independent", PATH)
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


class IndependentScorerTests(unittest.TestCase):
    def replay_fixture(self):
        scores = np.array([100] * 9 + [1] * 7 + [90] * 16, dtype=np.uint32)
        with (
            patch.object(CHECK, "DOCUMENTS", 32),
            patch.object(CHECK, "BLOCK_SIZE", 16),
        ):
            return CHECK.replay(scores, np.array([100, 90]), np.array([16, 16]), 1)[0]

    def measured_fixture(self):
        queries = [{"id": "authored-one"}, {"id": "authored-two"}]
        expected = self.replay_fixture()
        records = []
        for repeat in range(3):
            for query in queries:
                for offset in range(len(CHECK.POLICIES)):
                    policy = CHECK.POLICIES[(offset + repeat) % len(CHECK.POLICIES)]
                    outcome = {
                        key: copy.deepcopy(value)
                        for key, value in expected[policy].items()
                        if key != "overlap"
                    }
                    outcome["counters"]["ordering_comparisons"] = 1
                    if repeat:
                        outcome["trace"] = []
                    records.append(
                        {
                            "query_id": query["id"],
                            "repeat": repeat,
                            "policy": policy,
                            "elapsed_ns": 150,
                            "outcome": outcome,
                        }
                    )
        return queries, records, expected

    def test_real_membership_certificate_and_unsafe_alpha_are_distinct(self):
        scores = np.array([100] * 8 + [50] * 8 + [90] * 16, dtype=np.uint32)
        with (
            patch.object(CHECK, "DOCUMENTS", 32),
            patch.object(CHECK, "BLOCK_SIZE", 16),
        ):
            outputs, positives = CHECK.replay(
                scores, np.array([100, 90]), np.array([16, 16]), 1
            )
        self.assertEqual(positives, 32)
        self.assertEqual(outputs["alpha-0.50"]["overlap"], 0.8)
        self.assertEqual(outputs["certificate-90"]["overlap"], 1.0)
        self.assertEqual(outputs["certificate-90"]["counters"]["blocks_scored"], 2)

    def test_nine_members_stop_while_tenth_can_change(self):
        scores = np.array([100] * 9 + [1] * 7 + [90] * 16, dtype=np.uint32)
        with (
            patch.object(CHECK, "DOCUMENTS", 32),
            patch.object(CHECK, "BLOCK_SIZE", 16),
        ):
            outputs, _ = CHECK.replay(
                scores, np.array([100, 90]), np.array([16, 16]), 1
            )
        self.assertEqual(outputs["certificate-90"]["overlap"], 0.9)
        self.assertEqual(outputs["certificate-90"]["certified_members"], 9)
        self.assertEqual(outputs["certificate-90"]["counters"]["bound_products"], 2)
        self.assertEqual(outputs["certificate-90"]["counters"]["scoring_products"], 16)

    def test_zero_scores_use_canonical_document_ids_and_exhaustion(self):
        with (
            patch.object(CHECK, "DOCUMENTS", 31),
            patch.object(CHECK, "BLOCK_SIZE", 16),
        ):
            outputs, positives = CHECK.replay(
                np.zeros(31, dtype=np.uint32), np.zeros(2), np.zeros(2), 0
            )
        self.assertEqual(positives, 0)
        for row in outputs.values():
            self.assertEqual([hit["document"] for hit in row["hits"]], list(range(10)))
            self.assertEqual(row["counters"]["documents_scored"], 31)
            self.assertEqual(row["certified_members"], 10)

    def test_quantized_dot_products_and_oov_counter(self):
        vocabulary = {
            "a": (
                np.array([0, 20], dtype=np.uint32),
                np.array([255, 200], dtype=np.uint32),
            ),
            "b": (np.array([0], dtype=np.uint32), np.array([200], dtype=np.uint32)),
        }
        with (
            patch.object(CHECK, "DOCUMENTS", 32),
            patch.object(CHECK, "BLOCK_SIZE", 16),
        ):
            scores, bounds, products, matched = CHECK.exhaustive_and_bounds(
                "a a b missing", vocabulary
            )
        self.assertEqual(int(scores[0]), 710)
        self.assertEqual(int(scores[20]), 400)
        self.assertEqual(bounds.tolist(), [710, 400])
        self.assertEqual(products.tolist(), [2, 1])
        self.assertEqual(matched, 2)

    def test_malformed_wire_and_exact_integer_rescaling(self):
        for raw in [b"\xff" * 12, b"\x0a\x05x", b"\x09\x01"]:
            with self.assertRaises(ValueError):
                list(CHECK.fields(raw))
        self.assertEqual(CHECK.weights("a " * 35 + "b b c"), {"a": 32, "b": 2, "c": 1})

    def test_each_trace_field_and_required_presence_reject_corruption(self):
        _, records, expected = self.measured_fixture()
        valid = records[0]["outcome"]
        target = expected["exact"]
        CHECK.check_outcome(valid, target, True)
        for key in (
            "block",
            "bound",
            "next_bound",
            "kth_score",
            "ninth_score",
            "scoring_products",
        ):
            bad = copy.deepcopy(valid)
            original = bad["trace"][0][key]
            bad["trace"][0][key] = 7 if original is None else original + 1
            with self.subTest(field=key), self.assertRaises(AssertionError):
                CHECK.check_outcome(bad, target, True)
        missing = copy.deepcopy(valid)
        missing["trace"] = []
        with self.assertRaises(AssertionError):
            CHECK.check_outcome(missing, target, True)
        with self.assertRaises(AssertionError):
            CHECK.check_outcome(valid, target, False)

    def test_extra_missing_reordered_policies_and_changed_query_rejected(self):
        queries, records, _ = self.measured_fixture()
        CHECK.group_records(records, queries)
        corruptions = [records[:-1], records + [copy.deepcopy(records[0])]]
        for key, value in [("policy", "unplanned-policy"), ("query_id", "wrong-query")]:
            bad = copy.deepcopy(records)
            bad[0][key] = value
            corruptions.append(bad)
        reordered = copy.deepcopy(records)
        reordered[0], reordered[1] = reordered[1], reordered[0]
        corruptions.append(reordered)
        for bad in corruptions:
            with self.assertRaises(AssertionError):
                CHECK.group_records(bad, queries)

    def test_invalid_timing_values_rejected(self):
        queries, records, _ = self.measured_fixture()
        for elapsed in [-1, 1.5, float("nan"), float("inf"), True, "150", 2**128]:
            bad = copy.deepcopy(records)
            bad[0]["elapsed_ns"] = elapsed
            with self.subTest(elapsed=elapsed), self.assertRaises(AssertionError):
                CHECK.group_records(bad, queries)

    def test_source_derived_cohort_order_and_content_are_enforced(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for folder in ("source/impacts", "data", "results"):
                (root / folder).mkdir(parents=True)
            source = {str(i): "authored token" for i in range(1001)}
            body = "".join(f"{key}:{value}\n" for key, value in source.items()).encode()
            (root / "source/impacts/dev.pisa").write_bytes(body)
            source_hash = hashlib.sha256(body).hexdigest()

            def key(query_id):
                return hashlib.sha256(
                    f"torsten-suel-bmp-v1:{query_id}".encode()
                ).hexdigest()

            ordered = sorted(source, key=key)
            manifest = {
                "namespace": "torsten-suel-bmp-v1",
                "total_source_queries": 1001,
                "source_query_sha256": source_hash,
                "source_token_range": [2, 2],
                "cohorts": {},
            }
            for name, ids in (("dev", ordered[:200]), ("test", ordered[200:1000])):
                manifest["cohorts"][name] = [
                    {"query_id": query_id, "split_hash": key(query_id)}
                    for query_id in ids
                ]
                (root / f"data/queries-{name}.jsonl").write_text(
                    "".join(
                        json.dumps({"id": query_id, "query": source[query_id]}) + "\n"
                        for query_id in ids
                    )
                )
            (root / "results/cohort-manifest.json").write_text(json.dumps(manifest))
            self.assertEqual(len(CHECK.load_queries("test", root, source_hash)), 800)
            path = root / "data/queries-dev.jsonl"
            original = path.read_text()
            changed = original.splitlines()
            changed[0], changed[1] = changed[1], changed[0]
            path.write_text("\n".join(changed))
            with self.assertRaises(AssertionError):
                CHECK.load_queries("test", root, source_hash)
            path.write_text(original)
            altered = copy.deepcopy(manifest)
            altered["cohorts"]["test"][0]["split_hash"] = "wrong"
            (root / "results/cohort-manifest.json").write_text(json.dumps(altered))
            with self.assertRaises(AssertionError):
                CHECK.load_queries("test", root, source_hash)


if __name__ == "__main__":
    unittest.main()
