from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))

from partner_agent import (
    execute_tool,
    fetch_google_trends_pt,
    run_partner_agent,
    search_open_web,
)


REPO_ROOT = Path(__file__).resolve().parents[2]


class FakeResponse:
    def __init__(self, message: dict) -> None:
        self._message = message
        self.text = ""

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return {"choices": [{"message": self._message}]}


class PartnerAgentToolTests(unittest.TestCase):
    def test_open_web_search_extracts_dynamic_results(self) -> None:
        class FakeSearchResponse:
            text = """
            <div class="result">
              <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fwww.amazon.es%2Fideas">Ideas para organizar cocinas pequeñas</a>
              <a class="result__snippet">Productos compactos para el hogar.</a>
            </div>
            """

            def raise_for_status(self) -> None:
                return None

        result = search_open_web(
            "productos compactos Portugal",
            searcher=lambda query, limit: [],
            get=lambda *args, **kwargs: FakeSearchResponse(),
        )
        self.assertEqual("success", result["status"])
        self.assertEqual(1, len(result["results"]))
        self.assertEqual("https://www.amazon.es/ideas", result["results"][0]["url"])
        self.assertIn("cocinas pequeñas", result["results"][0]["title"])
        self.assertIn("1 条", result["summary"])
        self.assertTrue(result["next_actions"])
        self.assertEqual([], result["artifacts"])

    def test_open_web_search_prefers_metasearch_results(self) -> None:
        result = search_open_web(
            "novos produtos Portugal",
            searcher=lambda query, limit: [
                {
                    "title": "Tendências de organização",
                    "href": "https://example.pt/tendencias",
                    "body": "Novas ideias para casas pequenas.",
                }
            ],
        )
        self.assertEqual("success", result["status"])
        self.assertEqual("ddgs_metasearch", result["source"])

    def test_google_trends_tool_normalizes_live_frame(self) -> None:
        class FakeTrendClient:
            def __init__(self, **kwargs) -> None:
                self.payload = None

            def build_payload(self, keywords, timeframe, geo) -> None:
                self.payload = (keywords, timeframe, geo)

            def interest_over_time(self):
                return pd.DataFrame(
                    {
                        "organizador de cozinha": [10, 20, 30],
                        "comedouro automático": [30, 20, 10],
                    }
                )

        result = fetch_google_trends_pt(
            ["organizador de cozinha", "comedouro automático"],
            client_factory=FakeTrendClient,
        )
        self.assertEqual("ok", result["status"])
        self.assertEqual(30.0, result["metrics"]["organizador de cozinha"]["last"])
        self.assertEqual(
            "above_12m_average",
            result["metrics"]["organizador de cozinha"]["direction"],
        )

    def test_lists_current_candidates(self) -> None:
        result = execute_tool("list_candidates", repo_root=REPO_ROOT)
        self.assertEqual(3, len(result["candidates"]))

    def test_evaluates_organizer_with_existing_engine(self) -> None:
        result = execute_tool(
            "evaluate_product",
            {"sku_id": "ORG-KIT-EXPAND-01"},
            repo_root=REPO_ROOT,
        )
        self.assertEqual("TEST", result["decision_code"])
        self.assertEqual(5.35, result["contribution_eur"])
        self.assertEqual("41/55", result["score"])
        self.assertIn("first_batch_cash_eur", result)

    def test_simulation_does_not_write_and_can_change_decision(self) -> None:
        simulated = execute_tool(
            "simulate_cost",
            {"sku_id": "ORG-KIT-EXPAND-01", "factory_cny": 100},
            repo_root=REPO_ROOT,
        )
        original = execute_tool(
            "evaluate_product",
            {"sku_id": "ORG-KIT-EXPAND-01"},
            repo_root=REPO_ROOT,
        )
        self.assertTrue(simulated["simulation_only"])
        self.assertEqual("NO_GO", simulated["decision_code"])
        self.assertEqual("TEST", original["decision_code"])

    def test_simulation_can_apply_moq_cash_gate(self) -> None:
        simulated = execute_tool(
            "simulate_cost",
            {
                "sku_id": "ORG-KIT-EXPAND-01",
                "moq_units": 200,
                "first_batch_budget_eur": 500,
            },
            repo_root=REPO_ROOT,
        )
        self.assertEqual("VERIFY", simulated["decision_code"])
        self.assertGreater(simulated["first_batch_cash_eur"], 500)

    def test_red_compliance_cannot_be_bypassed(self) -> None:
        result = execute_tool(
            "simulate_cost",
            {"sku_id": "ORG-KIT-EXPAND-01", "compliance": "R", "price_eur": 100},
            repo_root=REPO_ROOT,
        )
        self.assertEqual("NO_GO", result["decision_code"])

    def test_screens_product_outside_repository_without_saving(self) -> None:
        result = execute_tool(
            "screen_new_product",
            {
                "name_zh": "可折叠旅行收纳袋",
                "name_pt": "saco de viagem dobrável",
                "factory_cny": 38,
                "price_eur": 29.9,
            },
            repo_root=REPO_ROOT,
        )
        self.assertTrue(result["provisional"])
        self.assertFalse(result["saved_to_repository"])
        self.assertIn("尚未验证", result["evidence_status"])
        self.assertEqual("OPEN-HYPOTHESIS", result["sku_id"])

    def test_open_discovery_instruction_is_not_limited_to_top3(self) -> None:
        from partner_agent import SYSTEM_PROMPT

        self.assertIn("不代表整个市场", SYSTEM_PROMPT)
        self.assertIn("6–10", SYSTEM_PROMPT)

    def test_function_call_loop_executes_allowlisted_tool(self) -> None:
        replies = iter(
            [
                FakeResponse(
                    {
                        "content": "",
                        "tool_calls": [
                            {
                                "id": "call_1",
                                "type": "function",
                                "function": {
                                    "name": "evaluate_product",
                                    "arguments": json.dumps(
                                        {"sku_id": "ORG-KIT-EXPAND-01"}
                                    ),
                                },
                            }
                        ],
                    }
                ),
                FakeResponse(
                    {
                        "content": "建议小预算测款；请先确认采购与物流。",
                    }
                ),
            ]
        )
        requests_seen: list[dict] = []

        def fake_post(*args, **kwargs):
            requests_seen.append(kwargs["json"])
            return next(replies)

        result = run_partner_agent(
            "这个收纳套装能做吗？",
            history=[],
            api_key="test-key",
            base_url="https://example.test/v1",
            model="tool-model",
            repo_root=REPO_ROOT,
            post=fake_post,
        )

        self.assertIn("小预算测款", result["answer"])
        self.assertEqual("evaluate_product", result["audit"][0]["tool"])
        self.assertEqual(2, len(requests_seen))
        tool_messages = requests_seen[1]["messages"]
        self.assertTrue(any(item["role"] == "tool" for item in tool_messages))

    def test_harness_can_choose_a_multi_tool_evidence_chain(self) -> None:
        def tool_reply(call_id: str, name: str, arguments: dict) -> FakeResponse:
            return FakeResponse(
                {
                    "content": "",
                    "tool_calls": [
                        {
                            "id": call_id,
                            "type": "function",
                            "function": {
                                "name": name,
                                "arguments": json.dumps(arguments),
                            },
                        }
                    ],
                }
            )

        replies = iter(
            [
                tool_reply("call_1", "list_candidates", {}),
                tool_reply(
                    "call_2",
                    "google_trends_pt",
                    {"sku_ids": ["ORG-KIT-EXPAND-01", "FEED-TIMER-01"]},
                ),
                tool_reply("call_3", "compare_candidates", {}),
                FakeResponse({"content": "证据链完成后，建议先测收纳套装。"}),
            ]
        )

        def fake_post(*args, **kwargs):
            return next(replies)

        trend_result = {
            "status": "ok",
            "metrics": {
                "organizador de gaveta expansível kit": {
                    "mean": 20.0,
                    "last": 25.0,
                    "max": 40.0,
                }
            },
        }
        with patch("partner_agent.fetch_google_trends_pt", return_value=trend_result):
            result = run_partner_agent(
                "完整评估当前候选，自己补需求证据。",
                history=[],
                api_key="test-key",
                base_url="https://example.test/v1",
                model="tool-model",
                repo_root=REPO_ROOT,
                post=fake_post,
            )

        self.assertEqual(
            ["list_candidates", "google_trends_pt", "compare_candidates"],
            [item["tool"] for item in result["audit"]],
        )
        self.assertEqual(4, result["steps"])
        self.assertIn("google_trends_pt", result["available_tools"])

    def test_open_discovery_can_search_beyond_repository(self) -> None:
        def tool_reply(call_id: str, query: str) -> FakeResponse:
            return FakeResponse(
                {
                    "content": "",
                    "tool_calls": [
                        {
                            "id": call_id,
                            "type": "function",
                            "function": {
                                "name": "web_search",
                                "arguments": json.dumps({"query": query}),
                            },
                        }
                    ],
                }
            )

        replies = iter(
            [
                tool_reply("search_1", "site:amazon.es productos hogar compactos"),
                tool_reply("search_2", "Portugal tendências organização casa"),
                FakeResponse(
                    {"content": "基于两组开放搜索线索，我找到了仓库之外的三个待验证方向。"}
                ),
            ]
        )

        def fake_post(*args, **kwargs):
            return next(replies)

        search_result = {
            "status": "ok",
            "query": "dynamic",
            "results": [
                {"title": "Produto novo", "url": "https://example.com/p", "snippet": ""}
            ],
        }
        with patch("partner_agent.search_open_web", return_value=search_result):
            result = run_partner_agent(
                "不要只看仓库，再找三个新候选。",
                history=[],
                api_key="test-key",
                base_url="https://example.test/v1",
                model="tool-model",
                repo_root=REPO_ROOT,
                post=fake_post,
            )

        self.assertEqual(["web_search", "web_search"], [x["tool"] for x in result["audit"]])
        self.assertIn("仓库之外", result["answer"])

    def test_deepseek_payload_uses_current_model_and_disables_thinking(self) -> None:
        payloads: list[dict] = []

        def fake_post(*args, **kwargs):
            payloads.append(kwargs["json"])
            return FakeResponse({"content": "你好，我会调用业务工具完成评估。"})

        run_partner_agent(
            "你好",
            history=[],
            api_key="test-key",
            base_url="https://api.deepseek.com",
            model="deepseek-v4-flash",
            repo_root=REPO_ROOT,
            post=fake_post,
        )

        self.assertEqual("deepseek-v4-flash", payloads[0]["model"])
        self.assertEqual({"type": "disabled"}, payloads[0]["thinking"])


if __name__ == "__main__":
    unittest.main()
