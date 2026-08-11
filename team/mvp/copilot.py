"""Core decision logic for the Portugal Commerce Copilot MVP.

The MVP deliberately keeps business-critical math and gates deterministic.
Live Trends and LLM copy are optional enrichments handled by the UI.
"""
from __future__ import annotations

import csv
import datetime as dt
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
)


SCORE_PROFILES: dict[str, dict[str, int]] = {
    "ORG-KIT-EXPAND-01": {
        "demand": 4,
        "competition": 2,
        "margin": 4,
        "video": 5,
        "compliance_ease": 5,
        "logistics": 4,
        "ecosystem": 3,
    },
    "FEED-TIMER-01": {
        "demand": 4,
        "competition": 2,
        "margin": 3,
        "video": 5,
        "compliance_ease": 2,
        "logistics": 3,
        "ecosystem": 4,
    },
    "HAIR-BRUSH-DRY-01": {
        "demand": 4,
        "competition": 1,
        "margin": 3,
        "video": 5,
        "compliance_ease": 2,
        "logistics": 3,
        "ecosystem": 2,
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
                "cost_assumptions": cost.get("assumptions", ""),
            }
        )
    return candidates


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


def decide_candidate(
    candidate: dict[str, Any], economics: dict[str, float], score_total: int
) -> dict[str, Any]:
    """Apply non-negotiable gates before ranking the opportunity."""
    compliance = str(candidate.get("compliance", "Y")).upper()
    margin = economics["contribution_margin_eur"]
    margin_pct = economics["margin_pct"]
    reasons: list[str] = []

    if compliance == "R":
        status = "NO_GO"
        label = "暂不做"
        reasons.append("合规红灯：不得进入测款。")
    elif margin <= 0:
        status = "NO_GO"
        label = "暂不做"
        reasons.append("当前售价下贡献毛利为负。")
    elif compliance == "G" and score_total >= 25 and margin_pct >= 0.15:
        status = "TEST"
        label = "建议小预算测款"
        reasons.append("评分、合规与贡献毛利同时过线。")
    elif score_total >= 22 and margin_pct >= 0.08:
        status = "VERIFY"
        label = "补证后再测"
        reasons.append("机会存在，但仍有至少一个关键门槛未完全通过。")
    else:
        status = "HOLD"
        label = "观察/改方案"
        reasons.append("综合分或毛利安全垫不足，先改货源、套装或售价。")

    if compliance == "Y":
        reasons.append("合规黄灯：证书、标签或说明书需人工核验。")
    if margin_pct < 0.15:
        reasons.append("贡献毛利率低于 15%，广告与退货波动会迅速吞掉利润。")
    if score_total < 25:
        reasons.append("综合评分低于优先测款线 25/35。")

    missing: list[str] = []
    assumptions = str(candidate.get("cost_assumptions", ""))
    if "unconfirmed" in assumptions or "rough" in assumptions:
        missing.append("真实出厂价与 MOQ")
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
) -> dict[str, Any]:
    economics = calculate_unit_economics(
        candidate, exchange_rate_cny_per_eur=exchange_rate_cny_per_eur
    )
    score_total = score_candidate(candidate.get("scores", {}))
    decision = decide_candidate(candidate, economics, score_total)
    return {
        "candidate": candidate,
        "economics": economics,
        "score_total": score_total,
        "decision": decision,
        "trend_metrics": trend_metrics,
    }


def build_partner_report(result: dict[str, Any]) -> str:
    candidate = result["candidate"]
    economics = result["economics"]
    decision = result["decision"]
    scores = candidate.get("scores", {})
    trend = result.get("trend_metrics")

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
| **总分** | **{result['score_total']}/35** |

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

## 合伙人补齐后才能开测

{missing}

## 建议的下一步

1. 合伙人确认真实采购价、MOQ、包装尺寸与交期。
2. 只用 €20–€50 小预算验证点击与询盘，不自动上架、不自动花钱。
3. 7 天后把点击、询盘、成交、CAC 和退货原因回填，再决定放大或杀掉。
"""
