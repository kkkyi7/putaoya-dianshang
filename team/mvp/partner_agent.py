"""Tool-using agent for Portugal e-commerce decisions.

The language model may choose which read-only tool to call, but all money,
scoring, and compliance decisions remain in the deterministic copilot module.
"""

from __future__ import annotations

from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, unquote, urlencode, urlparse

import requests

from agent_harness import AgentHarness, HarnessError, ToolRegistry
from copilot import (
    SUPPLIER_STATUSES,
    analyze_candidate,
    build_partner_report,
    load_candidates,
    score_max,
)


MVP_DIR = Path(__file__).resolve().parent
REPO_ROOT = MVP_DIR.parents[1]
MAX_TOOL_ROUNDS = 8


SYSTEM_PROMPT = """你是“葡萄牙电商 Agent”。

你的任务是帮助电商经营者发现机会、补齐事实、控制风险并采取下一步行动，但不替经营者执行高风险操作。

工作规则：
1. 默认使用简明中文；商品标题和上架文案可以保留欧洲葡语 pt-PT。
2. 凡是候选商品、成本、IVA、毛利、评分、合规或供应链结论（MOQ、首批资金、交期、供应商状态），必须先调用工具，不得心算或编造。
3. 明确区分“仓库已知”“当前估算”“仍待人工确认”。来源不足时仍可给条件式结论，但必须标注不确定性。
4. 合规红灯、负毛利和人工审批门不能被语言模型绕过。
5. 你只能分析、比较、模拟和生成报告；不能自动采购、上架、投放、付款或联系外部人员。
6. 每次建议都尽量写清：结论、依据、还要补什么、建议的下一步。避免技术术语和空泛鼓励。
7. 不展示隐藏思维过程；可以简短说明调用了哪些业务工具及其结果。
8. “仓库候选池”只是团队已经录入的数据，不代表整个市场。用户问“还有什么”“除了这几个”时，绝不能回答市场上没有其他候选。
9. 开放机会发现分两步：先提出 6–10 个明确标注为“待验证假设”的新品方向，不得编造销量、趋势、竞品价格或认证事实；再推荐最先拿供应商报价的 2 个。拿到采购价和目标售价后，调用 screen_new_product 做临时测算。
10. 如果用户没有指定方向，默认围绕“中国商品 → 葡萄牙 B2C”，优先非电器、小体积、低破损、可短视频演示、合规相对简单的商品；这只是探索偏好，不是市场证据。
11. 你运行在一个目标驱动 harness 中。收到目标后，自主判断还缺哪些证据，从注册工具中选择、执行、观察结果并继续，直到目标完成或明确说明外部工具不可用。不要把任何按钮、固定顺序或单个工具当作工作流。
12. 如果目标是“完整评估/比较候选”，不能只读取仓库评分就结束；应判断是否需要实时需求证据。Google Trends 与任务相关时，主动调用 google_trends_pt。它失败时可以降级，但必须展示失败和替代验证动作。
13. 不要在第一次工具调用后急于回答；先检查用户目标是否已经获得候选、需求、经济模型和合规四类必要证据。与目标无关的工具不要为了凑流程而调用。
14. 用户要求“再找几个/仓库之外/市场上还有什么”时，list_candidates 只能告诉你内部库存，不能完成目标。必须自主调用 web_search 做至少两个不同角度的开放检索，再基于搜索结果提出候选；不得再次以“仓库只有三个”为由结束。
15. 网页搜索结果只是线索。引用结果标题和 URL，区分搜索线索与已核实事实；发现关键词后可继续调用 google_trends_pt，拿到成本后再调用 screen_new_product。
16. 使用正常的电商产品语言，不把自己包装成用户的亲密关系，也不要使用身份化或营销化措辞。
"""


TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "list_candidates",
            "description": "列出仓库当前候选商品、SKU、合规灯和基础状态。",
            "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "开放网页搜索。用于在仓库之外寻找葡萄牙/西班牙电商、品类趋势、平台榜单和竞品线索；返回动态标题、摘要和 URL，不等同于事实核验。",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "具体搜索查询，可使用葡语、西语或英语以及 site: 限定"},
                    "max_results": {"type": "integer", "minimum": 1, "maximum": 10, "default": 5},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "google_trends_pt",
            "description": "查询 Google Trends 在葡萄牙（PT）近 12 个月的实时相对兴趣。可传仓库 SKU 或任意葡语关键词；适合补需求证据，数值不是销量。",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "仓库候选 SKU；不传关键词时由 SKU 取得葡语词",
                    },
                    "keywords": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "1–5 个要查询的葡语关键词",
                    },
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "evaluate_product",
            "description": "按仓库当前数据评估一个商品，返回评分、葡萄牙 IVA 口径毛利、供应链资金/交期、合规决策和待确认事实。",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku_id": {"type": "string", "description": "候选商品 SKU"}
                },
                "required": ["sku_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "compare_candidates",
            "description": "比较多个候选的决策、评分、单件贡献、贡献率和首批资金占用；不传 SKU 时比较全部 Top3。",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "要比较的 SKU 列表",
                    }
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "simulate_cost",
            "description": "模拟采购价、售价、物流、平台费、广告退货预留、合规灯、MOQ、交期或首批预算变化后的决策。只改变本次计算，不写回仓库。",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku_id": {"type": "string"},
                    "factory_cny": {"type": "number", "minimum": 0},
                    "price_eur": {"type": "number", "minimum": 0},
                    "freight_eur": {"type": "number", "minimum": 0},
                    "duty_eur": {"type": "number", "minimum": 0},
                    "fee_pct": {"type": "number", "minimum": 0, "maximum": 1},
                    "ads_reserve_eur": {"type": "number", "minimum": 0},
                    "return_reserve_eur": {"type": "number", "minimum": 0},
                    "compliance": {"type": "string", "enum": ["G", "Y", "R"]},
                    "moq_units": {"type": "integer", "minimum": 0},
                    "production_lead_days": {"type": "integer", "minimum": 0},
                    "shipping_lead_days": {"type": "integer", "minimum": 0},
                    "supplier_status": {
                        "type": "string",
                        "enum": ["confirmed", "unconfirmed", "multi_quote"],
                    },
                    "first_batch_budget_eur": {"type": "number", "minimum": 0},
                },
                "required": ["sku_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "screen_new_product",
            "description": "临时测算仓库之外的任意新品。采购价和目标售价必须来自用户或明确的情景假设；结果不写回仓库。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name_zh": {"type": "string", "description": "新品中文名"},
                    "name_pt": {"type": "string", "description": "欧洲葡语暂定名"},
                    "factory_cny": {"type": "number", "minimum": 0},
                    "price_eur": {"type": "number", "minimum": 0},
                    "freight_eur": {"type": "number", "minimum": 0, "default": 5},
                    "duty_eur": {"type": "number", "minimum": 0, "default": 1},
                    "fee_pct": {"type": "number", "minimum": 0, "maximum": 1, "default": 0.15},
                    "ads_reserve_eur": {"type": "number", "minimum": 0, "default": 5},
                    "return_reserve_eur": {"type": "number", "minimum": 0, "default": 2},
                    "compliance": {"type": "string", "enum": ["G", "Y", "R"], "default": "Y"},
                    "video_score": {"type": "integer", "minimum": 1, "maximum": 5},
                    "logistics_score": {"type": "integer", "minimum": 1, "maximum": 5},
                    "moq_units": {"type": "integer", "minimum": 0, "default": 50},
                    "production_lead_days": {"type": "integer", "minimum": 0, "default": 20},
                    "shipping_lead_days": {"type": "integer", "minimum": 0, "default": 25},
                    "supplier_status": {
                        "type": "string",
                        "enum": ["confirmed", "unconfirmed", "multi_quote"],
                        "default": "unconfirmed",
                    },
                    "first_batch_budget_eur": {"type": "number", "minimum": 0},
                },
                "required": ["name_zh", "factory_cny", "price_eur"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_selection_report",
            "description": "为一个候选生成完整的 Markdown 选品决策报告。",
            "parameters": {
                "type": "object",
                "properties": {
                    "sku_id": {"type": "string", "description": "候选商品 SKU"}
                },
                "required": ["sku_id"],
                "additionalProperties": False,
            },
        },
    },
]


class PartnerAgentError(RuntimeError):
    """A user-facing agent or provider error."""


class _DuckDuckGoResultParser(HTMLParser):
    """Extract organic result titles, links, and snippets from DDG HTML."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.results: list[dict[str, str]] = []
        self._capture_title = False
        self._capture_snippet = False

    @staticmethod
    def _classes(attrs: list[tuple[str, str | None]]) -> set[str]:
        value = next((value or "" for key, value in attrs if key == "class"), "")
        return set(value.split())

    @staticmethod
    def _href(attrs: list[tuple[str, str | None]]) -> str:
        return next((value or "" for key, value in attrs if key == "href"), "")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        classes = self._classes(attrs)
        if tag == "a" and "result__a" in classes:
            self.results.append({"title": "", "url": self._href(attrs), "snippet": ""})
            self._capture_title = True
        elif "result__snippet" in classes and self.results:
            self._capture_snippet = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "a":
            self._capture_title = False
        if tag in {"a", "div", "span"}:
            self._capture_snippet = False

    def handle_data(self, data: str) -> None:
        if not self.results:
            return
        text = " ".join(data.split())
        if not text:
            return
        if self._capture_title:
            self.results[-1]["title"] = (self.results[-1]["title"] + " " + text).strip()
        elif self._capture_snippet:
            self.results[-1]["snippet"] = (self.results[-1]["snippet"] + " " + text).strip()


def _unwrap_duckduckgo_url(value: str) -> str:
    if value.startswith("//"):
        value = "https:" + value
    parsed = urlparse(value)
    if parsed.netloc.endswith("duckduckgo.com") and parsed.path.startswith("/l/"):
        target = parse_qs(parsed.query).get("uddg", [""])[0]
        return unquote(target) if target else value
    return value


def search_open_web(
    query: str,
    *,
    max_results: int = 5,
    searcher: Callable[[str, int], list[dict[str, str]]] | None = None,
    get: Callable[..., Any] = requests.get,
) -> dict[str, Any]:
    """Search the open web without an additional API key."""
    query = " ".join(str(query).split())
    if not query:
        raise PartnerAgentError("网页搜索 query 不能为空")
    if len(query) > 300:
        raise PartnerAgentError("网页搜索 query 不能超过 300 个字符")
    max_results = max(1, min(10, int(max_results)))

    # Prefer the metasearch library so one blocked public engine does not make
    # the harness blind. Each backend is tried separately to preserve results
    # when another backend fails.
    if searcher is None:
        try:
            from ddgs import DDGS

            def searcher(text: str, limit: int) -> list[dict[str, str]]:
                client = DDGS(timeout=12)
                for backend in ("brave", "google", "bing", "mojeek"):
                    try:
                        found = client.text(
                            text,
                            region="pt-pt",
                            safesearch="moderate",
                            max_results=limit,
                            backend=backend,
                        )
                        if found:
                            return list(found)
                    except Exception:
                        continue
                return []
        except ImportError:
            searcher = None

    if searcher is not None:
        try:
            found = searcher(query, max_results)
            normalized = []
            for item in found[:max_results]:
                title = str(item.get("title") or "").strip()
                url = str(item.get("href") or item.get("url") or "").strip()
                snippet = str(item.get("body") or item.get("snippet") or "").strip()
                if title and url.startswith(("http://", "https://")):
                    normalized.append({"title": title, "url": url, "snippet": snippet})
            if normalized:
                return {
                    "status": "success",
                    "summary": f"开放搜索返回 {len(normalized)} 条仓库外线索",
                    "query": query,
                    "results": normalized,
                    "source": "ddgs_metasearch",
                    "warning": "搜索结果是动态线索，不代表销量、趋势或合规事实；需进一步打开来源或用其他工具交叉验证。",
                    "next_actions": [
                        "换一个角度再搜索一次并交叉验证",
                        "提取候选商品和 pt-PT 关键词后调用 google_trends_pt",
                        "拿到成本假设后调用 screen_new_product",
                    ],
                    "artifacts": [],
                }
        except Exception:
            pass

    # Dependency-free fallback for environments where DDGS is unavailable.
    try:
        response = get(
            "https://html.duckduckgo.com/html/?" + urlencode({"q": query}),
            headers={
                "User-Agent": "Mozilla/5.0 (compatible; PortugalCommerceHarness/0.2)"
            },
            timeout=20,
        )
        response.raise_for_status()
        parser = _DuckDuckGoResultParser()
        parser.feed(response.text)
        results = []
        for item in parser.results:
            url = _unwrap_duckduckgo_url(item["url"])
            if not item["title"] or not url.startswith(("http://", "https://")):
                continue
            results.append({**item, "url": url})
            if len(results) >= max_results:
                break
        return {
            "status": "success" if results else "warning",
            "summary": (
                f"开放搜索返回 {len(results)} 条仓库外线索"
                if results
                else "当前查询没有返回可用结果"
            ),
            "query": query,
            "results": results,
            "warning": "搜索结果是动态线索，不代表销量、趋势或合规事实；需进一步打开来源或用其他工具交叉验证。",
            "next_actions": (
                [
                    "换一个角度再搜索一次并交叉验证",
                    "提取候选商品和 pt-PT 关键词后调用 google_trends_pt",
                ]
                if results
                else ["缩短查询或改用葡语/英语关键词后重试一次"]
            ),
            "artifacts": [],
        }
    except Exception as exc:
        return {
            "status": "error",
            "summary": "公开搜索源暂不可用",
            "query": query,
            "results": [],
            "error_type": type(exc).__name__,
            "warning": "公开搜索源暂不可用；请调整查询或接入正式搜索 API。",
            "next_actions": [
                "换一个更短的查询重试一次",
                "仍失败则停止开放发现，并明确告诉用户需要接入正式搜索 API",
            ],
            "artifacts": [],
        }


def _candidate_map(repo_root: Path) -> dict[str, dict[str, Any]]:
    return {item["id"]: item for item in load_candidates(repo_root)}


def _get_candidate(sku_id: str, repo_root: Path) -> dict[str, Any]:
    candidates = _candidate_map(repo_root)
    if sku_id not in candidates:
        valid = ", ".join(candidates)
        raise PartnerAgentError(f"未知 SKU：{sku_id}。当前可用：{valid}")
    return dict(candidates[sku_id])


def fetch_google_trends_pt(
    keywords: list[str],
    *,
    client_factory: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Fetch comparable Google Trends interest for up to five PT keywords."""
    clean = list(dict.fromkeys(str(item).strip() for item in keywords if str(item).strip()))
    if not clean:
        raise PartnerAgentError("Google Trends 至少需要一个关键词")
    if len(clean) > 5:
        raise PartnerAgentError("Google Trends 单次最多比较 5 个关键词")

    if client_factory is None:
        from pytrends.request import TrendReq

        client_factory = TrendReq

    try:
        client = client_factory(hl="pt-PT", tz=0, timeout=(10, 20))
        client.build_payload(clean, timeframe="today 12-m", geo="PT")
        frame = client.interest_over_time()
        if frame is None or frame.empty:
            return {
                "status": "no_data",
                "geo": "PT",
                "timeframe": "today 12-m",
                "metrics": {},
                "warning": "Google Trends 没有返回数据；这不等于没有需求。",
            }

        metrics: dict[str, dict[str, Any]] = {}
        for keyword in clean:
            if keyword not in frame.columns:
                metrics[keyword] = {"status": "missing"}
                continue
            series = frame[keyword]
            mean = float(series.mean())
            last = float(series.iloc[-1])
            peak = float(series.max())
            if mean <= 0:
                direction = "insufficient"
            elif last >= mean * 1.15:
                direction = "above_12m_average"
            elif last <= mean * 0.85:
                direction = "below_12m_average"
            else:
                direction = "near_12m_average"
            metrics[keyword] = {
                "mean": round(mean, 1),
                "last": round(last, 1),
                "max": round(peak, 1),
                "direction": direction,
            }
        return {
            "status": "ok",
            "geo": "PT",
            "timeframe": "today 12-m",
            "metrics": metrics,
            "warning": "相对兴趣用于比较和方向判断，不是绝对搜索量或销量。多词结果在同一标尺下归一化。",
        }
    except Exception as exc:  # Live evidence must fail soft inside the harness.
        return {
            "status": "unavailable",
            "geo": "PT",
            "timeframe": "today 12-m",
            "metrics": {},
            "error_type": type(exc).__name__,
            "warning": "实时 Trends 暂不可用，常见原因是 Google 429；需要改用平台榜单、竞品评论或稍后重试。",
        }


def _result_summary(result: dict[str, Any]) -> dict[str, Any]:
    candidate = result["candidate"]
    economics = result["economics"]
    decision = result["decision"]
    supply = result.get("supply") or {}
    return {
        "sku_id": candidate["id"],
        "name_zh": candidate.get("name_zh"),
        "name_pt": candidate.get("name_pt"),
        "keyword": candidate.get("keyword") or candidate.get("name_pt"),
        "source_url": candidate.get("source_url") or "",
        "trends_note": candidate.get("trends_note") or "",
        "compliance": candidate.get("compliance"),
        "score": f"{result['score_total']}/{result.get('score_max') or score_max()}",
        "score_total": result["score_total"],
        "score_max": result.get("score_max") or score_max(),
        "decision": decision["label"],
        "decision_code": decision["status"],
        "price_eur_vat_included": round(economics["price_eur"], 2),
        "contribution_eur": round(economics["contribution_margin_eur"], 2),
        "contribution_rate": round(economics["margin_pct"], 4),
        "break_even_price_eur": round(economics["break_even_price_eur"], 2),
        "moq_units": supply["moq_units"],
        "first_batch_cash_eur": round(supply["first_batch_cash_eur"], 2),
        "first_batch_budget_eur": round(float(result.get("first_batch_budget_eur") or 0), 2),
        "total_lead_days": supply["total_lead_days"],
        "supplier_status": supply["supplier_status"],
        "reasons": decision["reasons"],
        "manual_confirmation_required": decision["missing"],
        "warning": "金额基于仓库当前假设；采购、物流、交期和合规事实经人工确认后才能执行。",
    }


def execute_tool(
    name: str,
    arguments: dict[str, Any] | None = None,
    *,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Execute one allow-listed, read-only business tool."""
    arguments = arguments or {}

    if name == "list_candidates":
        items = []
        for candidate in load_candidates(repo_root):
            result = analyze_candidate(candidate)
            summary = _result_summary(result)
            items.append(
                {
                    key: summary[key]
                    for key in (
                        "sku_id",
                        "name_zh",
                        "name_pt",
                        "keyword",
                        "source_url",
                        "trends_note",
                        "compliance",
                        "score",
                        "decision",
                    )
                }
            )
        return {"candidates": items}

    if name == "web_search":
        return search_open_web(
            str(arguments.get("query", "")),
            max_results=int(arguments.get("max_results", 5)),
        )

    if name == "google_trends_pt":
        candidates = _candidate_map(repo_root)
        keywords = [str(item) for item in arguments.get("keywords") or []]
        sku_ids = [str(item) for item in arguments.get("sku_ids") or []]
        if sku_ids:
            unknown = [sku for sku in sku_ids if sku not in candidates]
            if unknown:
                raise PartnerAgentError(f"未知 SKU：{', '.join(unknown)}")
            keywords.extend(str(candidates[sku].get("keyword") or candidates[sku]["name_pt"]) for sku in sku_ids)
        if not keywords:
            keywords = [
                str(item.get("keyword") or item.get("name_pt"))
                for item in candidates.values()
            ]
        result = fetch_google_trends_pt(keywords)
        if sku_ids:
            result["sku_keyword_map"] = {
                sku: str(candidates[sku].get("keyword") or candidates[sku]["name_pt"])
                for sku in sku_ids
            }
            if result.get("status") != "ok":
                result["fallback_repository_notes"] = {
                    sku: str(candidates[sku].get("trends_note") or "仓库暂无趋势备注")
                    for sku in sku_ids
                }
        return result

    if name == "evaluate_product":
        candidate = _get_candidate(str(arguments.get("sku_id", "")), repo_root)
        return _result_summary(analyze_candidate(candidate))

    if name == "compare_candidates":
        candidates = _candidate_map(repo_root)
        requested = arguments.get("sku_ids") or list(candidates)
        unknown = [sku for sku in requested if sku not in candidates]
        if unknown:
            raise PartnerAgentError(f"未知 SKU：{', '.join(unknown)}")
        return {
            "comparison": [
                _result_summary(analyze_candidate(dict(candidates[sku])))
                for sku in requested
            ],
            "ranking_rule": "先过合规、正毛利和首批资金硬门，再参考综合分和贡献率。",
        }

    if name == "simulate_cost":
        candidate = _get_candidate(str(arguments.get("sku_id", "")), repo_root)
        allowed = {
            "factory_cny",
            "price_eur",
            "freight_eur",
            "duty_eur",
            "fee_pct",
            "ads_reserve_eur",
            "return_reserve_eur",
            "compliance",
            "moq_units",
            "production_lead_days",
            "shipping_lead_days",
            "supplier_status",
        }
        applied: dict[str, Any] = {}
        budget = arguments.get("first_batch_budget_eur")
        for key in allowed:
            if key not in arguments:
                continue
            value = arguments[key]
            if key == "compliance":
                value = str(value).upper()
                if value not in {"G", "Y", "R"}:
                    raise PartnerAgentError("合规灯只能是 G、Y 或 R")
            elif key == "supplier_status":
                value = str(value).strip().lower()
                if value not in SUPPLIER_STATUSES:
                    raise PartnerAgentError("供应商状态只能是 confirmed、unconfirmed 或 multi_quote")
            elif key in {"moq_units", "production_lead_days", "shipping_lead_days"}:
                value = int(value)
                if value < 0:
                    raise PartnerAgentError(f"参数 {key} 超出允许范围")
            else:
                value = float(value)
                if value < 0 or (key == "fee_pct" and value > 1):
                    raise PartnerAgentError(f"参数 {key} 超出允许范围")
            candidate[key] = value
            applied[key] = value
        if budget is not None:
            budget = float(budget)
            if budget < 0:
                raise PartnerAgentError("参数 first_batch_budget_eur 超出允许范围")
            applied["first_batch_budget_eur"] = budget
        summary = _result_summary(
            analyze_candidate(candidate, first_batch_budget_eur=budget)
        )
        summary["simulation_only"] = True
        summary["applied_changes"] = applied
        return summary

    if name == "screen_new_product":
        required = ("name_zh", "factory_cny", "price_eur")
        missing = [key for key in required if arguments.get(key) in (None, "")]
        if missing:
            raise PartnerAgentError(f"临时测算缺少：{', '.join(missing)}")

        numeric_defaults = {
            "freight_eur": 5.0,
            "duty_eur": 1.0,
            "fee_pct": 0.15,
            "ads_reserve_eur": 5.0,
            "return_reserve_eur": 2.0,
        }
        numeric: dict[str, float] = {}
        for key, default in numeric_defaults.items():
            numeric[key] = float(arguments.get(key, default))
            if numeric[key] < 0 or (key == "fee_pct" and numeric[key] > 1):
                raise PartnerAgentError(f"参数 {key} 超出允许范围")

        factory_cny = float(arguments["factory_cny"])
        price_eur = float(arguments["price_eur"])
        if factory_cny < 0 or price_eur < 0:
            raise PartnerAgentError("采购价和目标售价不能为负数")

        compliance = str(arguments.get("compliance", "Y")).upper()
        if compliance not in {"G", "Y", "R"}:
            raise PartnerAgentError("合规灯只能是 G、Y 或 R")
        supplier_status = str(arguments.get("supplier_status") or "unconfirmed").strip().lower()
        if supplier_status not in SUPPLIER_STATUSES:
            raise PartnerAgentError("供应商状态只能是 confirmed、unconfirmed 或 multi_quote")

        # Unknown market dimensions stay conservative. Margin is derived from
        # the deterministic economics instead of being guessed by the model.
        provisional_scores = {
            "demand": 2,
            "competition": 2,
            "margin": 1,
            "video": int(arguments.get("video_score", 3)),
            "compliance_ease": 2 if compliance == "Y" else (4 if compliance == "G" else 1),
            "logistics": int(arguments.get("logistics_score", 3)),
            "ecosystem": 2,
            "supply": 2,
            "cash": 2,
            "leadtime": 2,
            "inventory": 2,
        }
        budget = arguments.get("first_batch_budget_eur")
        if budget is not None:
            budget = float(budget)
            if budget < 0:
                raise PartnerAgentError("参数 first_batch_budget_eur 超出允许范围")
        candidate = {
            "id": "OPEN-HYPOTHESIS",
            "name_zh": str(arguments["name_zh"]),
            "name_pt": str(arguments.get("name_pt") or "Nome pt-PT por validar"),
            "keyword": str(arguments.get("name_pt") or arguments["name_zh"]),
            "source_url": "",
            "trends_note": "开放机会假设，尚未补实时需求证据",
            "audience": "待人工确认",
            "pain": "待访谈或评论证据验证",
            "difference": "待竞品比较后确定",
            "pt_title": str(arguments.get("name_pt") or "Título pt-PT por validar"),
            "pt_bullets": [],
            "factory_cny": factory_cny,
            "price_eur": price_eur,
            "compliance": compliance,
            "moq_units": int(arguments.get("moq_units", 50)),
            "production_lead_days": int(arguments.get("production_lead_days", 20)),
            "shipping_lead_days": int(arguments.get("shipping_lead_days", 25)),
            "supplier_status": supplier_status,
            "scores": provisional_scores,
            "cost_assumptions": "open hypothesis; supplier and market data unconfirmed",
            **numeric,
        }
        first_pass = analyze_candidate(candidate, first_batch_budget_eur=budget)
        margin_rate = first_pass["economics"]["margin_pct"]
        if margin_rate >= 0.25:
            provisional_scores["margin"] = 5
        elif margin_rate >= 0.15:
            provisional_scores["margin"] = 4
        elif margin_rate >= 0.08:
            provisional_scores["margin"] = 3
        elif margin_rate > 0:
            provisional_scores["margin"] = 2
        result = analyze_candidate(candidate, first_batch_budget_eur=budget)
        summary = _result_summary(result)
        summary.update(
            {
                "provisional": True,
                "saved_to_repository": False,
                "assumptions_used": {
                    "factory_cny": factory_cny,
                    "price_eur": price_eur,
                    **numeric,
                },
                "evidence_status": "需求、竞争、合规和葡萄牙物流尚未验证，当前不能进入正式 Top3。",
                "next_research": [
                    "补葡萄牙搜索趋势或平台需求证据",
                    "收集至少 5 个竞品及评论痛点",
                    "取得供应商正式报价、MOQ、交期、包装尺寸重量",
                    "核验适用品类合规文件和葡萄牙物流报价",
                    "用首批资金占用对照预算上限",
                ],
            }
        )
        return summary

    if name == "generate_selection_report":
        candidate = _get_candidate(str(arguments.get("sku_id", "")), repo_root)
        result = analyze_candidate(candidate)
        return {
            **_result_summary(result),
            "report_markdown": build_partner_report(result),
        }

    raise PartnerAgentError(f"不允许调用工具：{name}")


def run_partner_agent(
    question: str,
    *,
    history: list[dict[str, str]] | None,
    api_key: str,
    base_url: str,
    model: str,
    repo_root: Path = REPO_ROOT,
    post: Callable[..., Any] = requests.post,
) -> dict[str, Any]:
    """Build the business tool registry and run the autonomous harness."""
    if not question.strip():
        raise PartnerAgentError("问题不能为空")
    if not base_url.strip() or not model.strip():
        raise PartnerAgentError("请配置模型和 OpenAI 兼容 Base URL")
    if not api_key and "api.openai.com" in base_url.lower():
        raise PartnerAgentError("使用 OpenAI 官方接口时需要 API Key；本地兼容接口可以留空。")

    registry = ToolRegistry()
    for schema in TOOL_SCHEMAS:
        tool_name = str(schema["function"]["name"])
        registry.register(
            schema,
            lambda arguments, name=tool_name: execute_tool(
                name, arguments, repo_root=repo_root
            ),
        )

    harness = AgentHarness(
        system_prompt=SYSTEM_PROMPT,
        registry=registry,
        api_key=api_key,
        base_url=base_url,
        model=model,
        max_steps=MAX_TOOL_ROUNDS,
        post=post,
    )
    try:
        outcome = harness.run(question, history=history)
    except HarnessError as exc:
        raise PartnerAgentError(str(exc)) from exc

    reports = [
        {"sku_id": item["sku_id"], "content": item["content"]}
        for item in outcome["artifacts"]
        if item.get("kind") == "selection_report"
    ]
    return {
        "answer": outcome["answer"],
        "audit": outcome["audit"],
        "reports": reports,
        "steps": outcome["steps"],
        "available_tools": outcome["available_tools"],
    }
