"""Streamlit UI for the Portugal Commerce Copilot MVP."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import requests
import streamlit as st


MVP_DIR = Path(__file__).resolve().parent
REPO_ROOT = MVP_DIR.parents[1]
sys.path.insert(0, str(MVP_DIR))

from copilot import (  # noqa: E402
    SCORE_FIELDS,
    SUPPLIER_STATUSES,
    analyze_candidate,
    build_partner_report,
    default_first_batch_budget_eur,
    load_candidates,
    score_max,
)
from deployment_security import (  # noqa: E402
    access_password,
    password_matches,
    server_api_key,
)
from partner_agent_ui import render_partner_agent  # noqa: E402
from weekly_report import list_weekly_reports, resolve_report_dir  # noqa: E402


st.set_page_config(
    page_title="Portugal Commerce Copilot",
    page_icon="🇵🇹",
    layout="wide",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 4.5rem; padding-bottom: 3rem;}
    .hero {padding: 1.35rem 1.5rem; border-radius: 18px; color: white;
           background: linear-gradient(120deg, #0b3b35, #167a62 62%, #d19a3a);}
    .hero h1 {margin: 0; font-size: 2rem;}
    .hero p {margin: .5rem 0 0; opacity: .9;}
    .gate {padding: .9rem 1rem; border: 1px solid #d9e3df; border-radius: 12px;
           background: #f7faf9; margin-bottom: .6rem;}
    [data-testid="stMetricValue"] {font-size: 1.6rem;}
    </style>
    """,
    unsafe_allow_html=True,
)


def require_access() -> None:
    """Stop public deployments at a small password gate when configured."""
    expected = access_password()
    if not expected or st.session_state.get("access_granted"):
        return

    st.title("🔐 Portugal Commerce Copilot")
    st.caption("这是电商 Agent 演示，请输入访问密码。")
    with st.form("access_gate", clear_on_submit=True):
        candidate = st.text_input("访问密码", type="password")
        submitted = st.form_submit_button("进入")
    if submitted:
        if password_matches(candidate, expected):
            st.session_state.access_granted = True
            st.rerun()
        st.error("访问密码不正确")
    st.stop()


require_access()

mode = st.radio(
    "工作模式",
    ["电商 Agent", "手动决策台", "周报档案"],
    horizontal=True,
    label_visibility="collapsed",
)
if mode == "电商 Agent":
    render_partner_agent(REPO_ROOT)
    st.stop()
if mode == "周报档案":
    report_dir = resolve_report_dir(REPO_ROOT)
    reports = list_weekly_reports(report_dir)
    st.markdown(
        """
        <section class="hero">
          <h1>周一选品周报档案</h1>
          <p>定时器每周一自动生成。这里只读已落盘的报告，不重新跑模型。</p>
        </section>
        """,
        unsafe_allow_html=True,
    )
    st.caption(f"档案目录：`{report_dir}`")
    if not reports:
        st.info("还没有周报。服务器装好定时器后，每周一早上会自动出现在这里。")
        st.stop()
    labels = {
        path: (
            "最新一期"
            if path.name == "weekly-report-latest.md"
            else path.stem.replace("weekly-report-", "")
        )
        for path in reports
    }
    selected = st.selectbox(
        "选择周报",
        reports,
        format_func=lambda path: labels[path],
    )
    content = selected.read_text(encoding="utf-8")
    st.download_button(
        "下载这份周报（Markdown）",
        data=content.encode("utf-8"),
        file_name=selected.name,
        mime="text/markdown",
        type="primary",
    )
    st.markdown(content)
    st.stop()

st.markdown(
    """
    <section class="hero">
      <h1>🇵🇹 Portugal Commerce Copilot · v0.1</h1>
      <p>把候选商品变成可解释的测款决策：需求证据 → 毛利门禁 → 合规灯 → pt-PT 草稿 → 下一步。</p>
    </section>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def cached_candidates() -> list[dict[str, Any]]:
    return load_candidates(REPO_ROOT)


def fetch_live_trend(keyword: str) -> dict[str, float]:
    from pytrends.request import TrendReq

    client = TrendReq(hl="pt-PT", tz=0, timeout=(10, 20), retries=1, backoff_factor=0.2)
    client.build_payload([keyword], timeframe="today 12-m", geo="PT")
    frame = client.interest_over_time()
    if frame is None or frame.empty or keyword not in frame.columns:
        raise RuntimeError("Google Trends 没有返回该关键词的数据")
    series = frame[keyword]
    return {
        "mean": float(series.mean()),
        "last": float(series.iloc[-1]),
        "max": float(series.max()),
    }


def call_openai_compatible(
    report: str, *, api_key: str, base_url: str, model: str
) -> str:
    endpoint = f"{base_url.rstrip('/')}/chat/completions"
    response = requests.post(
        endpoint,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": model,
            "temperature": 0.2,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "你是葡萄牙电商选品分析员。只能依据输入报告改写，不能新增销量、认证、尺寸或成本事实。"
                        "输出便于经营者决策的中文摘要：结论、三条依据、三项待确认、下一步。控制在350字。"
                    ),
                },
                {"role": "user", "content": report},
            ],
        },
        timeout=45,
    )
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


candidates = cached_candidates()
candidate_by_label = {
    f"{item['name_zh']} · {item['id']}": item for item in candidates
}

with st.sidebar:
    st.header("本次评估")
    selected_label = st.selectbox("选择样板候选", list(candidate_by_label))
    base = candidate_by_label[selected_label]
    st.caption("所有金额与合规判断都可修改；原始数据不会被自动覆盖。")
    exchange_rate = st.number_input("汇率：1 EUR = CNY", 1.0, 20.0, 8.1, 0.1)
    first_batch_budget = st.number_input(
        "首批预算上限 EUR",
        50.0,
        20000.0,
        float(default_first_batch_budget_eur()),
        50.0,
    )
    st.caption("MOQ 首批资金超过此上限时，即使评分过线也降为“补证后再测”。")
    st.divider()
    st.subheader("可选 LLM 增强")
    deployed_api_key = server_api_key()
    if deployed_api_key:
        api_key = deployed_api_key
        st.success("已连接服务器端模型凭据，密钥不会发送到浏览器。")
    else:
        api_key = st.text_input("API Key（仅当前会话）", value="", type="password")
    base_url = st.text_input(
        "OpenAI 兼容 Base URL",
        value=os.getenv(
            "DEEPSEEK_BASE_URL",
            os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com"),
        ),
    )
    model = st.text_input(
        "模型",
        value=os.getenv(
            "DEEPSEEK_MODEL",
            os.getenv("OPENAI_MODEL", "deepseek-v4-flash"),
        ),
    )
    st.caption("不填 Key 也能完整运行；LLM 只负责改写摘要，不参与毛利与合规决策。")

st.subheader("1 · 商品与证据")
left, right = st.columns([1, 1])
with left:
    name_zh = st.text_input("中文品名", value=base["name_zh"])
    name_pt = st.text_input("欧洲葡语品名", value=base["name_pt"])
    keyword = st.text_input("Google Trends PT 关键词", value=base["keyword"])
    source_url = st.text_input("需求/竞品来源", value=base.get("source_url", ""))
with right:
    audience = st.text_area("目标人群", value=base.get("audience", ""), height=70)
    pain = st.text_area("用户痛点", value=base.get("pain", ""), height=70)
    difference = st.text_area("差异化方案", value=base.get("difference", ""), height=70)

trend_key = f"trend::{base['id']}::{keyword}"
trend_metrics = st.session_state.get(trend_key)
trend_col, trend_note = st.columns([1, 3])
with trend_col:
    if st.button("刷新实时 Trends", width="stretch"):
        try:
            with st.spinner("正在查询 Portugal 近 12 个月相对兴趣…"):
                trend_metrics = fetch_live_trend(keyword)
            st.session_state[trend_key] = trend_metrics
        except Exception as exc:  # noqa: BLE001 - live data is optional
            st.warning(f"实时 Trends 暂不可用，继续使用仓库证据：{type(exc).__name__}")
with trend_note:
    if trend_metrics:
        st.info(
            f"实时相对兴趣：均值 {trend_metrics['mean']:.1f} · 最新 {trend_metrics['last']:.1f} · 峰值 {trend_metrics['max']:.1f}"
        )
    else:
        st.info(f"离线证据：{base.get('trends_note', '待补')}。实时查询失败不会阻断评估。")

st.subheader("2 · 单件经济模型与合规门")
cost_cols = st.columns(4)
factory_cny = cost_cols[0].number_input("出厂价 CNY", 0.0, 10000.0, float(base["factory_cny"]), 1.0)
freight_eur = cost_cols[1].number_input("头程/单 EUR", 0.0, 1000.0, float(base["freight_eur"]), 0.5)
duty_eur = cost_cols[2].number_input("关税杂费/单 EUR", 0.0, 1000.0, float(base["duty_eur"]), 0.5)
price_eur = cost_cols[3].number_input("含 IVA 售价 EUR", 0.0, 10000.0, float(base["price_eur"]), 0.5)

cost_cols_2 = st.columns(4)
fee_pct = cost_cols_2[0].number_input("平台费率", 0.0, 1.0, float(base["fee_pct"]), 0.01, format="%.2f")
ads_reserve = cost_cols_2[1].number_input("获客预留/单 EUR", 0.0, 1000.0, float(base["ads_reserve_eur"]), 0.5)
return_reserve = cost_cols_2[2].number_input("退货预留/单 EUR", 0.0, 1000.0, float(base["return_reserve_eur"]), 0.5)
compliance = cost_cols_2[3].selectbox(
    "合规灯", ["G", "Y", "R"], index=["G", "Y", "R"].index(base["compliance"])
)

supply_cols = st.columns(4)
moq_units = int(
    supply_cols[0].number_input("起订量 MOQ", 0, 100000, int(base.get("moq_units") or 0), 1)
)
production_lead_days = int(
    supply_cols[1].number_input(
        "生产交期（天）", 0, 365, int(base.get("production_lead_days") or 0), 1
    )
)
shipping_lead_days = int(
    supply_cols[2].number_input(
        "头程交期（天）", 0, 365, int(base.get("shipping_lead_days") or 0), 1
    )
)
supplier_status = supply_cols[3].selectbox(
    "供应商状态",
    list(SUPPLIER_STATUSES),
    index=list(SUPPLIER_STATUSES).index(base.get("supplier_status") or "unconfirmed"),
    format_func=lambda value: {
        "confirmed": "已确认报价",
        "unconfirmed": "未确认（估算）",
        "multi_quote": "已有多家比价",
    }[value],
)

st.subheader("3 · 机会评分（1–5）")
scores: dict[str, int] = {}
market_fields = SCORE_FIELDS[:7]
supply_fields = SCORE_FIELDS[7:]
st.caption("市场、内容与合规")
score_columns = st.columns(len(market_fields))
for column, (key, label) in zip(score_columns, market_fields):
    scores[key] = column.slider(label, 1, 5, int(base["scores"].get(key, 3)))
st.caption("供应链")
supply_score_columns = st.columns(len(supply_fields))
for column, (key, label) in zip(supply_score_columns, supply_fields):
    scores[key] = column.slider(label, 1, 5, int(base["scores"].get(key, 3)))

candidate = {
    **base,
    "name_zh": name_zh,
    "name_pt": name_pt,
    "keyword": keyword,
    "source_url": source_url,
    "audience": audience,
    "pain": pain,
    "difference": difference,
    "factory_cny": factory_cny,
    "freight_eur": freight_eur,
    "duty_eur": duty_eur,
    "price_eur": price_eur,
    "fee_pct": fee_pct,
    "ads_reserve_eur": ads_reserve,
    "return_reserve_eur": return_reserve,
    "compliance": compliance,
    "moq_units": moq_units,
    "production_lead_days": production_lead_days,
    "shipping_lead_days": shipping_lead_days,
    "supplier_status": supplier_status,
    "scores": scores,
}
result = analyze_candidate(
    candidate,
    trend_metrics=trend_metrics,
    exchange_rate_cny_per_eur=exchange_rate,
    first_batch_budget_eur=first_batch_budget,
)
economics = result["economics"]
decision = result["decision"]
supply = result["supply"]
report = build_partner_report(result)

st.divider()
st.subheader("智能体输出")
metrics = st.columns(5)
metrics[0].metric("决策", decision["label"])
metrics[1].metric("综合分", f"{result['score_total']}/{result.get('score_max') or score_max()}")
metrics[2].metric("贡献毛利", f"€{economics['contribution_margin_eur']:.2f}")
metrics[3].metric("贡献毛利率", f"{economics['margin_pct']:.1%}")
metrics[4].metric("保本售价", f"€{economics['break_even_price_eur']:.2f}")

if decision["status"] == "TEST":
    st.success(f"结论：{decision['label']}。建议只开小预算测试，不自动上架、不自动花钱。")
elif decision["status"] in {"VERIFY", "HOLD"}:
    st.warning(f"结论：{decision['label']}。先补齐关键事实，再决定是否测款。")
else:
    st.error(f"结论：{decision['label']}。当前存在硬门槛，不进入测款。")

tab1, tab2, tab3, tab4 = st.tabs(["决策依据", "成本透明账", "pt-PT 草稿", "开测待办"])
with tab1:
    for reason in decision["reasons"]:
        st.markdown(f"<div class='gate'>{reason}</div>", unsafe_allow_html=True)
    st.caption("决策规则固定且可审计；LLM 无权越过红灯、负毛利或人工审批门。")
with tab2:
    st.dataframe(
        {
            "项目": [
                "售价含 IVA",
                "采购折 EUR",
                "VAT/IVA",
                "平台费",
                "其他变动成本",
                "贡献毛利",
                "单件到岸成本",
                "首批资金占用",
                "首批预算上限",
            ],
            "EUR": [
                economics["price_eur"],
                economics["factory_eur"],
                economics["vat_eur"],
                economics["platform_fee_eur"],
                economics["fixed_cost_eur"] - economics["factory_eur"],
                economics["contribution_margin_eur"],
                supply["landed_cost_eur"],
                supply["first_batch_cash_eur"],
                first_batch_budget,
            ],
        },
        width="stretch",
        hide_index=True,
    )
    st.caption(
        f"MOQ {supply['moq_units']} 件 · 总交期 {supply['total_lead_days']} 天 · 供应商 {supply['supplier_status']}"
    )
with tab3:
    st.markdown(f"### {candidate.get('pt_title') or name_pt}")
    for bullet in candidate.get("pt_bullets", []):
        st.markdown(f"- {bullet}")
    st.warning("葡语必须由母语者终审；尺寸、认证、材质等硬参数只能来自供应商文件。")
with tab4:
    for item in decision["missing"]:
        st.checkbox(item, value=False, key=f"missing::{base['id']}::{item}")

download_col, llm_col = st.columns([1, 1])
with download_col:
    st.download_button(
        "下载选品决策报告（Markdown）",
        data=report.encode("utf-8"),
        file_name=f"{candidate['id']}-selection-report.md",
        mime="text/markdown",
        type="primary",
        width="stretch",
    )
with llm_col:
    if st.button("用 LLM 改写 350 字摘要", width="stretch"):
        if not api_key or not model:
            st.warning("请在左侧填写 API Key 与模型；不填写不影响其他功能。")
        else:
            try:
                with st.spinner("正在生成，不允许新增事实…"):
                    st.session_state["llm_summary"] = call_openai_compatible(
                        report, api_key=api_key, base_url=base_url, model=model
                    )
            except Exception as exc:  # noqa: BLE001 - provider-specific errors
                st.error(f"LLM 调用失败：{type(exc).__name__}: {exc}")

if st.session_state.get("llm_summary"):
    st.markdown("#### AI 决策摘要")
    st.write(st.session_state["llm_summary"])

st.caption(
    "v0.1 只做选品决策，不连接真实店铺、不自动采购、不自动投放。高风险动作始终由人确认。"
)
