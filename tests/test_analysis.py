import importlib.util
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

PATH = Path(__file__).resolve().parents[1] / "scripts/analyze.py"
SPEC = importlib.util.spec_from_file_location("analysis", PATH)
ANALYSIS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ANALYSIS)


class AnalysisTests(unittest.TestCase):
    def test_paired_constant_effect_and_zero_denominator(self):
        fixed = ANALYSIS.paired_interval([80] * 800, [100] * 800)
        self.assertEqual(fixed["paired_mean_difference"], -20)
        self.assertEqual(fixed["difference_95"], [-20, -20])
        self.assertAlmostEqual(fixed["relative_reduction"], 0.2)
        self.assertEqual(fixed["relative_reduction_95"], [0.2, 0.2])
        empty = ANALYSIS.paired_interval([0] * 800, [0] * 800)
        self.assertIsNone(empty["relative_reduction"])
        self.assertIsNone(empty["relative_reduction_95"])
        self.assertEqual(empty["undefined_relative_bootstrap_draws"], 2000)

    def test_development_selection_rejects_one_bad_query_and_breaks_ties_conservatively(
        self,
    ):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "results").mkdir()
            rows = []
            for index in range(200):
                for policy in ANALYSIS.POLICIES:
                    products = {
                        "exact": 40,
                        "alpha-0.25": 1,
                        "alpha-0.50": 10,
                        "alpha-0.75": 10,
                        "alpha-0.90": 20,
                        "alpha-0.95": 30,
                        "alpha-1.00": 40,
                        "certificate-90": 0,
                    }[policy]
                    rows.append(
                        {
                            "query_id": str(index),
                            "policy": policy,
                            "total_products": products,
                            "overlap": 0.8
                            if index == 0 and policy == "alpha-0.25"
                            else 1.0,
                        }
                    )
            (root / "results/dev-cases.json").write_text(json.dumps(rows))
            (root / "results/dev-validation.json").write_text('{"passed":true}')
            with patch.object(ANALYSIS, "ROOT", root):
                with contextlib.redirect_stdout(io.StringIO()):
                    ANALYSIS.choose()
                result = json.loads(
                    (root / "results/development-choice.json").read_text()
                )
                self.assertEqual(result["selected_policy"], "alpha-0.75")
                with self.assertRaises(ValueError):
                    ANALYSIS.choose()

    def test_selection_refuses_to_follow_held_out_measurement(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "results/private").mkdir(parents=True)
            (root / "results/private/test-native.jsonl").write_text("authored marker")
            with patch.object(ANALYSIS, "ROOT", root), self.assertRaises(ValueError):
                ANALYSIS.choose()


if __name__ == "__main__":
    unittest.main()
