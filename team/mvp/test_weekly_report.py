from __future__ import annotations

import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from weekly_report import generate_weekly_report, list_weekly_reports


REPO_ROOT = Path(__file__).resolve().parents[2]


class WeeklyReportTests(unittest.TestCase):
    def test_writes_deterministic_report_without_llm(self) -> None:
        fake_trends = {
            "status": "ok",
            "metrics": {
                "organizador de gaveta expandível kit": {
                    "mean": 20.0,
                    "last": 24.0,
                    "max": 40.0,
                }
            },
        }
        with tempfile.TemporaryDirectory() as raw_dir:
            report_dir = Path(raw_dir)
            outcome = generate_weekly_report(
                REPO_ROOT,
                report_dir,
                fetch_trends=True,
                run_agent=False,
                today=dt.date(2026, 8, 17),
                trend_fetcher=lambda keywords: fake_trends,
            )
            self.assertEqual("2026-W34", outcome["week"])
            self.assertTrue(outcome["dated_path"].exists())
            self.assertTrue(outcome["latest_path"].exists())
            self.assertFalse(outcome["agent_used"])
            markdown = outcome["markdown"]
            self.assertIn("葡萄牙选品周报 · 2026-W34", markdown)
            self.assertIn("本周对比", markdown)
            self.assertIn("供应链", markdown)
            self.assertIn("需要合伙人的三个决策", markdown)
            self.assertIn("可扩展厨柜收纳套装", markdown)
            self.assertIn("未配置模型密钥", markdown)
            listed = list_weekly_reports(report_dir)
            self.assertEqual(2, len(listed))
            self.assertEqual("weekly-report-latest.md", listed[0].name)

    def test_agent_failure_degrades_to_deterministic_report(self) -> None:
        def boom(*args, **kwargs):
            raise RuntimeError("provider down")

        with tempfile.TemporaryDirectory() as raw_dir:
            outcome = generate_weekly_report(
                REPO_ROOT,
                Path(raw_dir),
                fetch_trends=False,
                run_agent=True,
                today=dt.date(2026, 8, 17),
                agent_runner=boom,
                api_key="test-key",
            )
            self.assertIn("provider down", outcome["agent_error"] or "")
            self.assertIn("已降级为确定性周报", outcome["markdown"])


if __name__ == "__main__":
    unittest.main()
