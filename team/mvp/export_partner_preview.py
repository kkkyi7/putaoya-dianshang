"""Build shareable offline artifacts from the deterministic MVP analysis."""

from __future__ import annotations

import html
from pathlib import Path

from copilot import (
    SCORE_FIELDS,
    analyze_candidate,
    build_partner_report,
    load_candidates,
    score_max,
)


MVP_DIR = Path(__file__).resolve().parent
REPO_ROOT = MVP_DIR.parents[1]


def esc(value: object) -> str:
    return html.escape(str(value))


def money(value: float) -> str:
    return f"€{value:.2f}"


def render_candidate(result: dict) -> str:
    candidate = result["candidate"]
    economics = result["economics"]
    decision = result["decision"]
    supply = result.get("supply") or {}
    score_cap = result.get("score_max") or score_max()
    score_cells = "".join(
        f"<li><span>{esc(label)}</span><strong>{int(candidate['scores'].get(key, 1))}/5</strong></li>"
        for key, label in SCORE_FIELDS
    )
    reasons = "".join(f"<li>{esc(item)}</li>" for item in decision["reasons"])
    missing = "".join(f"<li>{esc(item)}</li>" for item in decision["missing"])
    bullets = "".join(f"<li>{esc(item)}</li>" for item in candidate.get("pt_bullets", []))
    return f"""
    <article class="candidate {decision['status'].lower()}">
      <div class="candidate-head">
        <div>
          <p class="eyebrow">{esc(candidate['id'])} · 合规 {esc(candidate.get('compliance', 'Y'))}</p>
          <h2>{esc(candidate.get('name_zh'))}</h2>
          <p class="muted">{esc(candidate.get('name_pt'))}</p>
        </div>
        <div class="decision">{esc(decision['label'])}</div>
      </div>
      <div class="metrics">
        <div><span>综合分</span><strong>{result['score_total']}/{score_cap}</strong></div>
        <div><span>含税售价</span><strong>{money(economics['price_eur'])}</strong></div>
        <div><span>单件贡献</span><strong>{money(economics['contribution_margin_eur'])}</strong></div>
        <div><span>贡献率</span><strong>{economics['margin_pct']:.1%}</strong></div>
      </div>
      <details open>
        <summary>为什么是这个结论</summary>
        <ul>{reasons}</ul>
      </details>
      <div class="grid">
        <section>
          <h3>{len(SCORE_FIELDS)} 维评分</h3>
          <ul class="scores">{score_cells}</ul>
        </section>
        <section>
          <h3>成本口径</h3>
          <table>
            <tr><td>采购折欧</td><td>{money(economics['factory_eur'])}</td></tr>
            <tr><td>葡萄牙 IVA 预留</td><td>{money(economics['vat_eur'])}</td></tr>
            <tr><td>平台费</td><td>{money(economics['platform_fee_eur'])}</td></tr>
            <tr><td>其余成本</td><td>{money(economics['fixed_cost_eur'] - economics['factory_eur'])}</td></tr>
            <tr><th>保本含税售价</th><th>{money(economics['break_even_price_eur'])}</th></tr>
            <tr><td>首批资金占用</td><td>{money(supply.get('first_batch_cash_eur', 0))}</td></tr>
            <tr><td>总交期</td><td>{int(supply.get('total_lead_days', 0))} 天</td></tr>
          </table>
        </section>
      </div>
      <div class="grid">
        <section>
          <h3>pt-PT 上架草稿</h3>
          <p><strong>{esc(candidate.get('pt_title'))}</strong></p>
          <ul>{bullets}</ul>
        </section>
        <section>
          <h3>开测前必须补齐</h3>
          <ul class="checklist">{missing}</ul>
        </section>
      </div>
    </article>
    """


def build_html(results: list[dict]) -> str:
    recommended = next((item for item in results if item["decision"]["status"] == "TEST"), results[0])
    cards = "".join(
        f"""
        <div class="card {result['decision']['status'].lower()}">
          <span>{esc(result['candidate']['name_zh'])}</span>
          <strong>{esc(result['decision']['label'])}</strong>
          <small>{result['score_total']}/{result.get('score_max') or score_max()} · {money(result['economics']['contribution_margin_eur'])}/单</small>
        </div>
        """
        for result in results
    )
    details = "".join(render_candidate(result) for result in results)
    candidate = recommended["candidate"]
    economics = recommended["economics"]
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <title>葡萄牙电商 Agent · 决策预览</title>
  <style>
    :root {{ --ink:#172018; --muted:#667067; --paper:#f5f1e8; --card:#fffdf8; --line:#dcd6c9; --green:#176b45; --amber:#a65c00; --red:#a63232; }}
    * {{ box-sizing:border-box; }} body {{ margin:0; color:var(--ink); background:var(--paper); font-family:Inter,"PingFang SC","Microsoft YaHei",sans-serif; line-height:1.55; }}
    main {{ width:min(1080px,calc(100% - 32px)); margin:0 auto 64px; }}
    header {{ padding:72px 0 38px; border-bottom:1px solid var(--line); }}
    h1 {{ margin:10px 0 14px; max-width:780px; font-size:clamp(34px,6vw,66px); line-height:1.02; letter-spacing:-.04em; }}
    h2 {{ margin:2px 0 0; font-size:30px; }} h3 {{ margin:0 0 12px; font-size:16px; }}
    .eyebrow {{ margin:0; color:var(--green); font-size:12px; font-weight:800; letter-spacing:.13em; text-transform:uppercase; }}
    .lede {{ max-width:760px; color:var(--muted); font-size:18px; }}
    .hero-result {{ display:inline-flex; gap:10px; align-items:center; margin-top:18px; padding:12px 16px; border:1px solid #a8cbb7; border-radius:99px; background:#e8f5ec; }}
    .hero-result strong {{ color:var(--green); }}
    .cards {{ display:grid; grid-template-columns:repeat(3,1fr); gap:14px; margin:28px 0 38px; }}
    .card {{ min-height:130px; padding:18px; display:flex; flex-direction:column; gap:7px; border:1px solid var(--line); border-radius:18px; background:var(--card); }}
    .card strong {{ font-size:18px; }} .card small,.muted {{ color:var(--muted); }} .test {{ border-color:#9bcaae; }} .verify {{ border-color:#dfc18f; }} .no_go {{ border-color:#e0a7a7; }}
    .candidate {{ margin:26px 0; padding:28px; border:1px solid var(--line); border-radius:22px; background:var(--card); box-shadow:0 10px 28px rgba(48,42,31,.05); }}
    .candidate-head {{ display:flex; justify-content:space-between; gap:20px; align-items:flex-start; padding-bottom:20px; border-bottom:1px solid var(--line); }}
    .decision {{ padding:9px 13px; border-radius:999px; background:#e8f5ec; color:var(--green); font-weight:800; white-space:nowrap; }}
    .verify .decision {{ background:#fff3dd; color:var(--amber); }} .no_go .decision {{ background:#fdeaea; color:var(--red); }}
    .metrics {{ display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin:22px 0; }}
    .metrics div {{ padding:14px; border-radius:14px; background:#f2eee5; }} .metrics span,.metrics strong {{ display:block; }} .metrics span {{ color:var(--muted); font-size:12px; }} .metrics strong {{ margin-top:3px; font-size:22px; }}
    details {{ padding:15px 17px; border:1px solid var(--line); border-radius:14px; }} summary {{ cursor:pointer; font-weight:750; }}
    .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:28px; margin-top:28px; }}
    ul {{ padding-left:20px; }} .scores {{ list-style:none; padding:0; margin:0; }} .scores li {{ display:flex; justify-content:space-between; padding:7px 0; border-bottom:1px dotted var(--line); }}
    table {{ width:100%; border-collapse:collapse; }} td,th {{ padding:7px 0; text-align:left; border-bottom:1px dotted var(--line); }} td:last-child,th:last-child {{ text-align:right; }}
    .note {{ margin-top:34px; padding:18px; color:var(--muted); border-left:4px solid var(--amber); background:#fff8e9; }}
    footer {{ padding-top:30px; color:var(--muted); font-size:13px; }}
    @media (max-width:760px) {{ .cards,.grid {{ grid-template-columns:1fr; }} .metrics {{ grid-template-columns:1fr 1fr; }} .candidate-head {{ display:block; }} .decision {{ display:inline-block; margin-top:14px; }} }}
    @media print {{ body {{ background:white; }} header {{ padding-top:20px; }} .candidate {{ break-inside:avoid; box-shadow:none; }} details {{ display:block; }} }}
  </style>
</head>
<body><main>
  <header>
    <p class="eyebrow">Portugal Commerce Copilot · v0.1</p>
    <h1>不是聊天机器人，<br>是可核算的选品决策台。</h1>
    <p class="lede">把候选商品、葡萄牙 IVA、采购物流、平台费、广告退货预留和合规门槛放进同一个可审计流程。无 API Key 也能工作。</p>
    <div class="hero-result"><span>今天的建议</span><strong>{esc(candidate.get('name_zh'))}小预算测款</strong><span>{money(economics['contribution_margin_eur'])}/单</span></div>
  </header>
  <section class="cards">{cards}</section>
  <p class="note"><strong>范围说明：</strong>当前成本和需求证据含估算，开测前必须补齐真实采购价、MOQ、包装尺寸重量、葡萄牙物流报价和适用品类合规文件。Agent 不会自动上架、采购或花广告费。</p>
  {details}
  <footer>由仓库当前 Top3 数据生成 · 金额使用含 23% 葡萄牙 IVA 的口径 · 可直接打印为 PDF</footer>
</main></body></html>"""


def main() -> None:
    results = [analyze_candidate(item) for item in load_candidates(REPO_ROOT)]
    preview_path = MVP_DIR / "partner-preview.html"
    report_path = MVP_DIR / "sample-partner-report.md"
    preview_html = "\n".join(line.rstrip() for line in build_html(results).splitlines()) + "\n"
    preview_path.write_text(preview_html, encoding="utf-8")
    recommended = next((item for item in results if item["decision"]["status"] == "TEST"), results[0])
    report_path.write_text(build_partner_report(recommended), encoding="utf-8")
    print(preview_path)
    print(report_path)


if __name__ == "__main__":
    main()
