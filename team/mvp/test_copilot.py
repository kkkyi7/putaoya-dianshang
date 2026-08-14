from __future__ import annotations

import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from copilot import (
    TEST_SCORE_MIN,
    analyze_candidate,
    build_partner_report,
    load_candidates,
    score_max,
)


REPO_ROOT = Path(__file__).resolve().parents[2]


class CopilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.candidates = load_candidates(REPO_ROOT)
        cls.by_id = {item["id"]: item for item in cls.candidates}

    def test_loads_current_top3(self) -> None:
        self.assertEqual(3, len(self.candidates))

    def test_score_max_tracks_field_count(self) -> None:
        self.assertEqual(55, score_max())
        self.assertEqual(39, TEST_SCORE_MIN)

    def test_organizer_passes_small_test_gate(self) -> None:
        organizer = self.by_id["ORG-KIT-EXPAND-01"]
        result = analyze_candidate(organizer)
        self.assertEqual("TEST", result["decision"]["status"])
        self.assertAlmostEqual(5.3, result["economics"]["contribution_margin_eur"], places=1)
        self.assertEqual(41, result["score_total"])
        self.assertLessEqual(result["supply"]["first_batch_cash_eur"], result["first_batch_budget_eur"])

    def test_feeder_and_dryer_keep_existing_decisions(self) -> None:
        feeder = analyze_candidate(self.by_id["FEED-TIMER-01"])
        dryer = analyze_candidate(self.by_id["HAIR-BRUSH-DRY-01"])
        self.assertEqual("HOLD", feeder["decision"]["status"])
        self.assertEqual(33, feeder["score_total"])
        self.assertEqual("NO_GO", dryer["decision"]["status"])
        self.assertEqual(30, dryer["score_total"])

    def test_red_compliance_always_blocks(self) -> None:
        candidate = dict(self.candidates[0])
        candidate["compliance"] = "R"
        result = analyze_candidate(candidate)
        self.assertEqual("NO_GO", result["decision"]["status"])

    def test_moq_cash_gate_downgrades_test_to_verify(self) -> None:
        candidate = dict(self.by_id["ORG-KIT-EXPAND-01"])
        candidate["moq_units"] = 200
        result = analyze_candidate(candidate, first_batch_budget_eur=500)
        self.assertEqual("VERIFY", result["decision"]["status"])
        self.assertTrue(
            any("首批资金占用" in item for item in result["decision"]["reasons"])
        )

    def test_partner_report_contains_auditable_sections(self) -> None:
        result = analyze_candidate(self.candidates[0])
        report = build_partner_report(result)
        self.assertIn("单件经济模型", report)
        self.assertIn("供应链视角", report)
        self.assertIn("pt-PT 上架草稿", report)
        self.assertIn("开始测试前待补齐", report)
        self.assertIn(f"{result['score_total']}/{score_max()}", report)
        self.assertNotIn("合伙人", report)


if __name__ == "__main__":
    unittest.main()
