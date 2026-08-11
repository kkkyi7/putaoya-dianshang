from __future__ import annotations

import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from copilot import analyze_candidate, build_partner_report, load_candidates


REPO_ROOT = Path(__file__).resolve().parents[2]


class CopilotTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.candidates = load_candidates(REPO_ROOT)

    def test_loads_current_top3(self) -> None:
        self.assertEqual(3, len(self.candidates))

    def test_organizer_passes_small_test_gate(self) -> None:
        organizer = next(c for c in self.candidates if c["id"] == "ORG-KIT-EXPAND-01")
        result = analyze_candidate(organizer)
        self.assertEqual("TEST", result["decision"]["status"])
        self.assertAlmostEqual(5.3, result["economics"]["contribution_margin_eur"], places=1)
        self.assertEqual(27, result["score_total"])

    def test_red_compliance_always_blocks(self) -> None:
        candidate = dict(self.candidates[0])
        candidate["compliance"] = "R"
        result = analyze_candidate(candidate)
        self.assertEqual("NO_GO", result["decision"]["status"])

    def test_partner_report_contains_auditable_sections(self) -> None:
        result = analyze_candidate(self.candidates[0])
        report = build_partner_report(result)
        self.assertIn("单件经济模型", report)
        self.assertIn("pt-PT 上架草稿", report)
        self.assertIn("开始测试前待补齐", report)
        self.assertNotIn("合伙人", report)


if __name__ == "__main__":
    unittest.main()
