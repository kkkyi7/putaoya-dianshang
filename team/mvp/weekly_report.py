"""Generate the Monday selection weekly report without requiring a UI session."""

from __future__ import annotations

import datetime as dt
import os
import sys
from pathlib import Path
from typing import Any, Callable

MVP_DIR = Path(__file__).resolve().parent
if str(MVP_DIR) not in sys.path:
    sys.path.insert(0, str(MVP_DIR))

from copilot import (  # noqa: E402
    analyze_candidate,
    default_first_batch_budget_eur,
    load_candidates,
    score_max,
)
from deployment_security import server_api_key  # noqa: E402
from partner_agent import fetch_google_trends_pt, run_partner_agent  # noqa: E402


REPO_ROOT = MVP_DIR.parents[1]
WEEKLY_AGENT_GOAL = (
    "完整评估当前 Top3。自己判断需要哪些证据，需求证据不足时查 Google Trends，"
    "结合毛利、合规和供应链资金占用给出测试顺序，并列出开测前必须补齐的事实。"
    "然后开放搜索葡萄牙市场，找 2 个仓库外的新候选方向，明确标注为待验证假设。"
)


def resolve_report_dir(repo_root: Path = REPO_ROOT) -> Path:
    raw = os.getenv("REPORT_DIR", "").strip()
    return Path(raw) if raw else repo_root / "reports"


def iso_week_label(today: dt.date | None = None) -> str:
    current = today or dt.date.today()
    year, week, _weekday = current.isocalendar()
    return f"{year}-W{week:02d}"


def list_weekly_reports(report_dir: Path) -> list[Path]:
    if not report_dir.exists():
        return []
    dated = sorted(
        (
            path
            for path in report_dir.glob("weekly-report-*.md")
            if path.is_file() and path.name != "weekly-report-latest.md"
        ),
        key=lambda path: path.name,
        reverse=True,
    )
    latest = report_dir / "weekly-report-latest.md"
    if latest.exists():
        return [latest, *dated]
    return dated


def _trend_for_candidate(
    candidate: dict[str, Any],
    *,
    fetch_trends: bool,
    trend_fetcher: Callable[[list[str]], dict[str, Any]] | None,
) -> tuple[dict[str, float] | None, dict[str, Any] | None]:
    if not fetch_trends:
        return None, None
    keyword = str(candidate.get("keyword") or candidate.get("name_pt") or "").strip()
    if not keyword:
        return None, {"status": "skipped", "warning": "没有可用于 Trends 的关键词。"}
    fetcher = trend_fetcher or fetch_google_trends_pt
    raw = fetcher([keyword])
    metrics = (raw or {}).get("metrics") or {}
    point = metrics.get(keyword)
    if (raw or {}).get("status") == "ok" and isinstance(point, dict):
        return {
            "mean": float(point.get("mean") or 0),
            "last": float(point.get("last") or 0),
            "max": float(point.get("max") or 0),
        }, raw
    return None, raw


def collect_candidate_results(
    repo_root: Path,
    *,
    fetch_trends: bool = True,
    trend_fetcher: Callable[[list[str]], dict[str, Any]] | None = None,
    first_batch_budget_eur: float | None = None,
) -> list[dict[str, Any]]:
    budget = (
        first_batch_budget_eur
        if first_batch_budget_eur is not None
        else default_first_batch_budget_eur()
    )
    results: list[dict[str, Any]] = []
    for candidate in load_candidates(repo_root):
        trend_metrics, trend_raw = _trend_for_candidate(
            candidate, fetch_trends=fetch_trends, trend_fetcher=trend_fetcher
        )
        result = analyze_candidate(
            candidate,
            trend_metrics=trend_metrics,
            first_batch_budget_eur=budget,
        )
        result["trend_raw"] = trend_raw
        results.append(result)
    return results


def _partner_decisions(results: list[dict[str, Any]]) -> list[str]:
    recommended = next(
        (item for item in results if item["decision"]["status"] == "TEST"),
        None,
    )
    if recommended is None:
        recommended = next(
            (item for item in results if item["decision"]["status"] == "VERIFY"),
            None,
        )
    if recommended is None:
        return [
            "选哪个：本周没有过门禁的测款对象，先改货源、售价或合规材料。",
            "花多少：本周不建议花钱。",
            "停不停：继续观察，不要压货。",
        ]
    candidate = recommended["candidate"]
    return [
        f"选哪个：{candidate.get('name_zh')}（`{candidate.get('id')}`）——{recommended['decision']['label']}。",
        "花多少：只用 €20–€50 验证点击与询盘，不自动上架、不自动花钱。",
        "停不停：7 天后看点击、询盘、成交和退货；未补齐供应商与交期事实前不要放大。",
    ]


def build_weekly_markdown(
    results: list[dict[str, Any]],
    *,
    week: str,
    generated_at: dt.date | None = None,
    agent_section: str | None = None,
    agent_error: str | None = None,
) -> str:
    generated = (generated_at or dt.date.today()).isoformat()
    score_cap = score_max()
    budget = (
        results[0]["first_batch_budget_eur"]
        if results
        else default_first_batch_budget_eur()
    )
    rows = []
    details = []
    missing_all: list[str] = []
    for result in results:
        candidate = result["candidate"]
        economics = result["economics"]
        supply = result["supply"]
        decision = result["decision"]
        trend = result.get("trend_metrics")
        trend_raw = result.get("trend_raw") or {}
        if trend:
            trend_text = (
                f"均值 {trend['mean']:.1f} / 最新 {trend['last']:.1f} / 峰值 {trend['max']:.1f}"
            )
        elif trend_raw.get("warning"):
            trend_text = str(trend_raw["warning"])
        else:
            trend_text = candidate.get("trends_note") or "尚未补实时趋势数据"
        rows.append(
            "| {name} | `{sku}` | {score}/{cap} | €{margin:.2f} | {rate:.1%} | €{cash:.2f} | {lead} 天 | {status} | {label} |".format(
                name=candidate.get("name_zh"),
                sku=candidate.get("id"),
                score=result["score_total"],
                cap=score_cap,
                margin=economics["contribution_margin_eur"],
                rate=economics["margin_pct"],
                cash=supply["first_batch_cash_eur"],
                lead=supply["total_lead_days"],
                status=supply["supplier_status"],
                label=decision["label"],
            )
        )
        reasons = "\n".join(f"- {item}" for item in decision["reasons"])
        missing = "\n".join(f"- [ ] {item}" for item in decision["missing"])
        missing_all.extend(decision["missing"])
        details.append(
            f"""### {candidate.get('name_zh')} · `{candidate.get('id')}`

- 决策：**{decision['label']}**
- 含税售价：€{economics['price_eur']:.2f}
- 贡献毛利：€{economics['contribution_margin_eur']:.2f}（{economics['margin_pct']:.1%}）
- 首批资金：€{supply['first_batch_cash_eur']:.2f} / 预算上限 €{budget:.0f}
- 总交期：{supply['total_lead_days']} 天
- Trends：{trend_text}

{reasons}

待补：

{missing}
"""
        )
    unique_missing = list(dict.fromkeys(missing_all))
    missing_block = "\n".join(f"- [ ] {item}" for item in unique_missing) or "- [ ] 无"
    decisions = "\n".join(f"{index}. {item}" for index, item in enumerate(_partner_decisions(results), start=1))
    comparison_rows = "\n".join(rows)
    detail_blocks = "\n".join(details)
    agent_block = ""
    if agent_section:
        agent_block = f"## Agent 周评\n\n{agent_section.strip()}\n\n"
    elif agent_error:
        agent_block = (
            "## Agent 周评\n\n"
            f"> 本次未写入模型点评，已降级为确定性周报。原因：{agent_error}\n\n"
        )
    else:
        agent_block = "## Agent 周评\n\n> 未配置模型密钥，本周只输出确定性评估。\n\n"

    return f"""# 葡萄牙选品周报 · {week}

- 生成日期：{generated}
- 口径：葡萄牙 23% IVA；评分满分 {score_cap}；首批预算上限 €{budget:.0f}
- 性质：证据报告 + 验证计划，不是已经过市场验证的销量结论

## 本周对比

| 商品 | SKU | 评分 | 贡献毛利 | 贡献率 | 首批资金 | 交期 | 供应商 | 决策 |
|---|---|---:|---:|---:|---:|---:|---|---|
{comparison_rows}

{agent_block}## 逐个候选

{detail_blocks}
## 待补事实

{missing_block}

## 需要合伙人的三个决策

{decisions}

> Agent 只分析和出报告，不能自动采购、上架、投放或付款。
"""


def maybe_agent_commentary(
    *,
    api_key: str | None = None,
    base_url: str | None = None,
    model: str | None = None,
    repo_root: Path = REPO_ROOT,
    agent_runner: Callable[..., dict[str, Any]] | None = None,
) -> tuple[str | None, str | None]:
    key = (api_key if api_key is not None else server_api_key()).strip()
    if not key:
        return None, None
    runner = agent_runner or run_partner_agent
    try:
        outcome = runner(
            WEEKLY_AGENT_GOAL,
            history=[],
            api_key=key,
            base_url=(
                base_url
                or os.getenv("DEEPSEEK_BASE_URL")
                or os.getenv("OPENAI_BASE_URL")
                or "https://api.deepseek.com"
            ),
            model=(
                model
                or os.getenv("DEEPSEEK_MODEL")
                or os.getenv("OPENAI_MODEL")
                or "deepseek-v4-flash"
            ),
            repo_root=repo_root,
        )
        answer = str(outcome.get("answer") or "").strip()
        return (answer or None), None
    except Exception as exc:  # Live model is optional enrichment.
        return None, f"{type(exc).__name__}: {exc}"


def write_weekly_report(markdown: str, report_dir: Path, week: str) -> tuple[Path, Path]:
    report_dir.mkdir(parents=True, exist_ok=True)
    dated = report_dir / f"weekly-report-{week}.md"
    latest = report_dir / "weekly-report-latest.md"
    dated.write_text(markdown, encoding="utf-8")
    latest.write_text(markdown, encoding="utf-8")
    return dated, latest


def generate_weekly_report(
    repo_root: Path = REPO_ROOT,
    report_dir: Path | None = None,
    *,
    fetch_trends: bool = True,
    run_agent: bool = True,
    today: dt.date | None = None,
    trend_fetcher: Callable[[list[str]], dict[str, Any]] | None = None,
    agent_runner: Callable[..., dict[str, Any]] | None = None,
    first_batch_budget_eur: float | None = None,
    api_key: str | None = None,
) -> dict[str, Any]:
    week = iso_week_label(today)
    target_dir = report_dir or resolve_report_dir(repo_root)
    results = collect_candidate_results(
        repo_root,
        fetch_trends=fetch_trends,
        trend_fetcher=trend_fetcher,
        first_batch_budget_eur=first_batch_budget_eur,
    )
    agent_section = None
    agent_error = None
    if run_agent:
        agent_section, agent_error = maybe_agent_commentary(
            api_key=api_key,
            repo_root=repo_root,
            agent_runner=agent_runner,
        )
    markdown = build_weekly_markdown(
        results,
        week=week,
        generated_at=today,
        agent_section=agent_section,
        agent_error=agent_error,
    )
    dated, latest = write_weekly_report(markdown, target_dir, week)
    return {
        "week": week,
        "report_dir": target_dir,
        "dated_path": dated,
        "latest_path": latest,
        "results": results,
        "markdown": markdown,
        "agent_used": bool(agent_section),
        "agent_error": agent_error,
    }


def main() -> int:
    outcome = generate_weekly_report()
    print(outcome["dated_path"])
    print(outcome["latest_path"])
    if outcome["agent_error"]:
        print(f"agent_degraded: {outcome['agent_error']}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
