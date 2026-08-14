"""Core decision logic for the Portugal Commerce Copilot MVP.

The MVP deliberately keeps business-critical math and gates deterministic.
Live Trends and LLM copy are optional enrichments handled by the UI.
"""
from __future__ import annotations

import csv
import datetime as dt
import os
from pathlib import Path
from typing import Any


SCORE_FIELDS: tuple[tuple[str, str], ...] = (
    ("demand", "需求证据"),
    ("competition", "竞争空间"),
    ("margin", "毛利空间"),
    ("video", "视频可拍性"),
    ("compliance_ease", "合规容易度"),
    ("logistics", "物流友好"),
    ("ecosystem", "复购/配件生态"),
    ("supply", "供应商可靠与可替代性"),
    ("cash", "MOQ 资金占用与周转"),
    ("leadtime", "交期与补货弹性"),
    ("inventory", "库存/破损/季节风险"),
)

DEFAULT_FIRST_BATCH_BUDGET_EUR = 500.0
LEAD_TIME_WARN_DAYS = 45
SUPPLIER_STATUSES = ("confirmed", "unconfirmed", "multi_quote")
TEST_SCORE_MIN = 39
VERIFY_SCORE_MIN = 34


def score_max() -> int:
    return len(SCORE_FIELDS) * 5


def default_first_batch_budget_eur() -> float:
    raw = os.getenv("FIRST_BATCH_BUDGET_EUR", "").strip()
    if not raw:
        return DEFAULT_FIRST_BATCH_BUDGET_EUR
    try:
        value = float(raw)
    except ValueError:
        return DEFAULT_FIRST_BATCH_BUDGET_EUR
    return value if value > 0 else DEFAULT_FIRST_BATCH_BUDGET_EUR


SCORE_PROFILES: dict[str, dict[str, int]] = {
    "ORG-KIT-EXPAND-01": {
        "demand": 4,
        "competition": 2,
        "margin": 4,
        "video": 5,
        "compliance_ease": 5,
        "logistics": 4,
        "ecosystem": 3,
        "supply": 4,
        "cash": 4,
        "leadtime": 3,
        "inventory": 3,
    },
    "FEED-TIMER-01": {
        "demand": 4,
        "competition": 2,
        "margin": 3,
        "video": 5,
        "compliance_ease": 2,
        "logistics": 3,
        "ecosystem": 4,
        "supply": 3,
        "cash": 2,
        "leadtime": 3,
        "inventory": 2,
    },
    "HAIR-BRUSH-DRY-01": {
        "demand": 4,
        "competition": 1,
        "margin": 3,
        "video": 5,
        "compliance_ease": 2,
        "logistics": 3,
        "ecosystem": 2,
        "supply": 3,
        "cash": 2,
        "leadtime": 3,
        "inventory": 2,
    },
}


COPY_PROFILES: dict[str, dict[str, Any]] = {
    "ORG-KIT-EXPAND-01": {
        "audience": "葡萄牙小厨房、租房家庭与重视收纳的消费者",
        "pain": "抽屉杂乱、找东西慢、空间利用率低",
        "difference": "可扩展的刀叉盘与调料模块组合，而不是单个低价收纳盒",
        "title": "Organizador de Gaveta de Cozinha Expandível – Kit de Arrumação",
        "bullets": [
            "Adapta-se à largura da gaveta sem ferramentas.",
            "Kit para talheres e especiarias que aproveita melhor o espaço.",
            "Transformação antes/depois fácil de mostrar em poucos segundos.",
        ],
    },
    "FEED-TIMER-01": {
        "audience": "工作时间不固定、短途出行的猫狗主人",
        "pain": "无法准时喂食，担心宠物独自在家",
        "difference": "非 Wi-Fi 定时款，降低隐私与配网复杂度",
        "title": "Comedouro Automático com Temporizador para Cães e Gatos",
        "bullets": [
            "Programa refeições mesmo quando está fora de casa.",
            "Funcionamento simples, sem aplicação nem ligação Wi-Fi.",
            "Peças removíveis para uma limpeza mais prática.",
        ],
    },
    "HAIR-BRUSH-DRY-01": {
        "audience": "希望缩短早晨造型时间的葡萄牙消费者",
        "pain": "吹风与梳理分两步，耗时且容易毛躁",
        "difference": "吹干与造型合一，但必须有安全认证和差异配件",
        "title": "Escova Secadora para Secar e Modelar o Cabelo",
        "bullets": [
            "Seca e modela num único passo.",
            "Pensada para uma rotina mais rápida antes de sair.",
            "Utilizar apenas com ficha europeia e documentação de segurança válida.",
        ],
    },
}


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def load_candidates(repo_root: Path) -> list[dict[str, Any]]:
    """Load current Top3 candidates and their main cost scenario."""
    selection_path = repo_root / "data" / "selection-board.csv"
    cost_path = repo_root / "data" / "cost-table.csv"

    with selection_path.open(encoding="utf-8-sig", newline="") as handle:
        selections = list(csv.DictReader(handle))
    with cost_path.open(encoding="utf-8-sig", newline="") as handle:
        costs = list(csv.DictReader(handle))

    main_cost: dict[str, dict[str, str]] = {}
    for row in costs:
        sku = row["sku_id"]
        assumptions = row.get("assumptions", "")
        if sku not in main_cost or "sensitivity" not in assumptions:
            if sku not in main_cost or "sensitivity" in main_cost[sku].get("assumptions", ""):
                main_cost[sku] = row

    candidates: list[dict[str, Any]] = []
    for row in selections:
        if row.get("status") != "top3":
            continue
        sku = row["id"]
        cost = main_cost.get(sku, {})
        copy = COPY_PROFILES.get(sku, {})
        candidates.append(
            {
                **row,
                "keyword": row.get("name_pt", ""),
                "scores": dict(SCORE_PROFILES.get(sku, {})),
                "audience": copy.get("audience", ""),
                "pain": copy.get("pain", ""),
                "difference": copy.get("difference", ""),
                "pt_title": copy.get("title", row.get("name_pt", "")),
                "pt_bullets": list(copy.get("bullets", [])),
                "factory_cny": _to_float(cost.get("factory_cny")),
                "freight_eur": _to_float(cost.get("freight_eur")),
                "duty_eur": _to_float(cost.get("duty_eur")),
                "fee_pct": _to_float(cost.get("fee_pct"), 0.15),
                "ads_reserve_eur": _to_float(cost.get("ads_reserve_eur")),
                "return_reserve_eur": _to_float(cost.get("return_reserve_eur")),
                "price_eur": _to_float(cost.get("price_eur")),
                "moq_units": int(_to_float(cost.get("moq_units"))),
                "production_lead_days": int(_to_float(cost.get("production_lead_days"))),
                "shipping_lead_days": int(_to_float(cost.get("shipping_lead_days"))),
                "supplier_status": _normalize_supplier_status(cost.get("supplier_status")),
                "cost_assumptions": cost.get("assumptions", ""),
            }
        )
    return candidates


def _normalize_supplier_status(value: Any) -> str:
    status = str(value or "unconfirmed").strip().lower()
    return status if status in SUPPLIER_STATUSES else "unconfirmed"


def calculate_unit_economics(
    candidate: dict[str, Any],
    *,
    exchange_rate_cny_per_eur: float = 8.1,
    vat_rate: float = 0.23,
) -> dict[str, float]:
    """Calculate contribution margin from a VAT-inclusive selling price."""
    price = _to_float(candidate.get("price_eur"))
    factory_eur = _to_float(candidate.get("factory_cny")) / max(
        exchange_rate_cny_per_eur, 0.01
    )
    freight = _to_float(candidate.get("freight_eur"))
    duty = _to_float(candidate.get("duty_eur"))
    fee_pct = _to_float(candidate.get("fee_pct"), 0.15)
    ads = _to_float(candidate.get("ads_reserve_eur"))
    returns = _to_float(candidate.get("return_reserve_eur"))

    vat = price * vat_rate / (1 + vat_rate)
    platform_fee = price * fee_pct
    fixed_cost = factory_eur + freight + duty + ads + returns
    total_variable_cost = fixed_cost + vat + platform_fee
    contribution_margin = price - total_variable_cost
    margin_pct = contribution_margin / price if price else 0.0
    price_coefficient = 1 - (vat_rate / (1 + vat_rate)) - fee_pct
    break_even_price = fixed_cost / price_coefficient if price_coefficient > 0 else 0.0

    return {
        "price_eur": price,
        "factory_eur": factory_eur,
        "vat_eur": vat,
        "platform_fee_eur": platform_fee,
        "fixed_cost_eur": fixed_cost,
        "total_variable_cost_eur": total_variable_cost,
        "contribution_margin_eur": contribution_margin,
        "margin_pct": margin_pct,
        "break_even_price_eur": break_even_price,
    }


def score_candidate(scores: dict[str, Any]) -> int:
    return sum(max(1, min(5, int(scores.get(key, 1)))) for key, _ in SCORE_FIELDS)


def supply_chain_snapshot(
    candidate: dict[str, Any], economics: dict[str, float]
) -> dict[str, Any]:
    """Deterministic first-batch cash, lead time, and supplier snapshot."""
    moq = max(0, int(_to_float(candidate.get("moq_units"))))
    production = max(0, int(_to_float(candidate.get("production_lead_days"))))
    shipping = max(0, int(_to_float(candidate.get("shipping_lead_days"))))
    landed = (
        economics["factory_eur"]
        + _to_float(candidate.get("freight_eur"))
        + _to_float(candidate.get("duty_eur"))
    )
    return {
        "moq_units": moq,
        "production_lead_days": production,
        "shipping_lead_days": shipping,
        "total_lead_days": production + shipping,
        "supplier_status": _normalize_supplier_status(candidate.get("supplier_status")),
        "landed_cost_eur": landed,
        "first_batch_cash_eur": moq * landed,
    }


def decide_candidate(
    candidate: dict[str, Any],
    economics: dict[str, float],
    score_total: int,
    *,
    first_batch_budget_eur: float | None = None,
    supply: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Apply non-negotiable gates before ranking the opportunity."""
    compliance = str(candidate.get("compliance", "Y")).upper()
    margin = economics["contribution_margin_eur"]
    margin_pct = economics["margin_pct"]
    budget = (
        first_batch_budget_eur
        if first_batch_budget_eur is not None
        else default_first_batch_budget_eur()
    )
    snapshot = supply or supply_chain_snapshot(candidate, economics)
    score_cap = score_max()
    reasons: list[str] = []

    if compliance == "R":
        status = "NO_GO"
        label = "暂不做"
        reasons.append("合规红灯：不得进入测款。")
    elif margin <= 0:
        status = "NO_GO"
        label = "暂不做"
        reasons.append("当前售价下贡献毛利为负。")
    elif compliance == "G" and score_total >= TEST_SCORE_MIN and margin_pct >= 0.15:
        status = "TEST"
        label = "建议小预算测款"
        reasons.append("评分、合规与贡献毛利同时过线。")
    elif score_total >= VERIFY_SCORE_MIN and margin_pct >= 0.08:
        status = "VERIFY"
        label = "补证后再测"
        reasons.append("机会存在，但仍有至少一个关键门槛未完全通过。")
    else:
        status = "HOLD"
        label = "观察/改方案"
        reasons.append("综合分或毛利安全垫不足，先改货源、套装或售价。")

    if (
        status == "TEST"
        and snapshot["first_batch_cash_eur"] > budget
    ):
        status = "VERIFY"
        label = "补证后再测"
        reasons.insert(
            0,
            (
                f"MOQ 首批资金占用 €{snapshot['first_batch_cash_eur']:.2f} "
                f"超过首批预算上限 €{budget:.0f}，先压低起订量或改货源。"
            ),
        )

    if compliance == "Y":
        reasons.append("合规黄灯：证书、标签或说明书需人工核验。")
    if margin_pct < 0.15:
        reasons.append("贡献毛利率低于 15%，广告与退货波动会迅速吞掉利润。")
    if score_total < TEST_SCORE_MIN:
        reasons.append(f"综合评分低于优先测款线 {TEST_SCORE_MIN}/{score_cap}。")
    if snapshot["total_lead_days"] > LEAD_TIME_WARN_DAYS:
        reasons.append(
            f"总交期 {snapshot['total_lead_days']} 天超过 {LEAD_TIME_WARN_DAYS} 天，测款成功后补货弹性不足。"
        )
    if snapshot["supplier_status"] != "confirmed":
        reasons.append("供应商报价尚未确认，当前供应链数字仍是估算。")

    missing: list[str] = []
    assumptions = str(candidate.get("cost_assumptions", ""))
    if "unconfirmed" in assumptions or "rough" in assumptions:
        missing.append("真实出厂价与 MOQ")
    if snapshot["supplier_status"] != "confirmed":
        missing.append("供应商正式报价、MOQ 与可替代货源")
    if snapshot["moq_units"] <= 0:
        missing.append("可执行的起订量")
    if snapshot["total_lead_days"] <= 0:
        missing.append("生产与头程交期")
    missing.extend(["包装后尺寸/重量", "葡萄牙实际物流报价"])
    if compliance == "Y":
        missing.append("CE/欧代/标签等适用品类文件")
    if not candidate.get("source_url"):
        missing.append("可追溯的需求或竞品来源")

    return {
        "status": status,
        "label": label,
        "reasons": reasons,
        "missing": list(dict.fromkeys(missing)),
    }


def analyze_candidate(
    candidate: dict[str, Any],
    *,
    trend_metrics: dict[str, float] | None = None,
    exchange_rate_cny_per_eur: float = 8.1,
    first_batch_budget_eur: float | None = None,
) -> dict[str, Any]:
    budget = (
        first_batch_budget_eur
        if first_batch_budget_eur is not None
        else default_first_batch_budget_eur()
    )
    economics = calculate_unit_economics(
        candidate, exchange_rate_cny_per_eur=exchange_rate_cny_per_eur
    )
    supply = supply_chain_snapshot(candidate, economics)
    score_total = score_candidate(candidate.get("scores", {}))
    decision = decide_candidate(
        candidate,
        economics,
        score_total,
        first_batch_budget_eur=budget,
        supply=supply,
    )
    return {
        "candidate": candidate,
        "economics": economics,
        "supply": supply,
        "score_total": score_total,
        "score_max": score_max(),
        "first_batch_budget_eur": budget,
        "decision": decision,
        "trend_metrics": trend_metrics,
    }


def build_partner_report(result: dict[str, Any]) -> str:
    candidate = result["candidate"]
    economics = result["economics"]
    decision = result["decision"]
    supply = result.get("supply") or supply_chain_snapshot(candidate, economics)
    scores = candidate.get("scores", {})
    trend = result.get("trend_metrics")
    score_cap = result.get("score_max") or score_max()
    budget = result.get("first_batch_budget_eur") or default_first_batch_budget_eur()
    supplier_labels = {
        "confirmed": "已确认报价",
        "unconfirmed": "未确认（估算）",
        "multi_quote": "已有多家比价",
    }

    score_rows = "\n".join(
        f"| {label} | {int(scores.get(key, 1))}/5 |" for key, label in SCORE_FIELDS
    )
    trend_text = (
        f"Google Trends PT：近12个月均值 {trend['mean']:.1f}，最新 {trend['last']:.1f}，峰值 {trend['max']:.1f}。"
        if trend
        else f"当前证据备注：{candidate.get('trends_note') or '尚未补实时趋势数据'}。"
    )
    bullets = "\n".join(f"- {item}" for item in candidate.get("pt_bullets", []))
    reasons = "\n".join(f"- {item}" for item in decision["reasons"])
    missing = "\n".join(f"- [ ] {item}" for item in decision["missing"])

    return f"""# 葡萄牙选品决策报告 · {candidate.get('name_zh')}

- 生成日期：{dt.date.today().isoformat()}
- 决策：**{decision['label']}**
- SKU：`{candidate.get('id')}`
- 目标市场：Portugal
- 目标售价（含 IVA）：**€{economics['price_eur']:.2f}**

## 一句话结论

{decision['label']}。{decision['reasons'][0]}

## 证据与定位

- 葡语关键词：`{candidate.get('keyword')}`
- 目标人群：{candidate.get('audience')}
- 用户痛点：{candidate.get('pain')}
- 差异化：{candidate.get('difference')}
- {trend_text}
- 来源：{candidate.get('source_url') or '待补'}

> Trends 是相对兴趣，不是销量；所有估算在确认货源与平台数据后更新。

## 评分

| 维度 | 分数 |
|---|---:|
{score_rows}
| **总分** | **{result['score_total']}/{score_cap}** |

## 供应链视角

| 项目 | 值 |
|---|---:|
| 起订量 MOQ | {supply['moq_units']} 件 |
| 单件到岸成本 | €{supply['landed_cost_eur']:.2f} |
| 首批资金占用 | €{supply['first_batch_cash_eur']:.2f} |
| 首批预算上限 | €{budget:.0f} |
| 生产交期 | {supply['production_lead_days']} 天 |
| 头程交期 | {supply['shipping_lead_days']} 天 |
| 总交期 | {supply['total_lead_days']} 天 |
| 供应商状态 | {supplier_labels.get(supply['supplier_status'], supply['supplier_status'])} |

> 首批资金 = MOQ ×（采购折欧 + 头程 + 关税）。超过预算上限时，即使评分过线也不进入小预算测款。交期与供应商状态只提示风险，不单独否决点击测试。

## 单件经济模型

| 项目 | 金额 |
|---|---:|
| 含税售价 | €{economics['price_eur']:.2f} |
| 采购折欧元 | €{economics['factory_eur']:.2f} |
| VAT/IVA 预留 | €{economics['vat_eur']:.2f} |
| 平台费 | €{economics['platform_fee_eur']:.2f} |
| 其他固定变动成本 | €{economics['fixed_cost_eur'] - economics['factory_eur']:.2f} |
| **贡献毛利** | **€{economics['contribution_margin_eur']:.2f}（{economics['margin_pct']:.1%}）** |
| 保本含税售价 | €{economics['break_even_price_eur']:.2f} |

## 为什么是这个决定

{reasons}

## pt-PT 上架草稿

**{candidate.get('pt_title') or candidate.get('name_pt')}**

{bullets or '- 待葡语文案生成'}

> 必须由葡萄牙母语者终审；不得补写未经供应商确认的尺寸、材质、认证或功效。

## 开始测试前待补齐

{missing}

## 建议的下一步

1. 确认真实采购价、MOQ、包装尺寸与交期。
2. 只用 €20–€50 小预算验证点击与询盘，不自动上架、不自动花钱。
3. 7 天后把点击、询盘、成交、CAC 和退货原因回填，再决定放大或杀掉。
"""
