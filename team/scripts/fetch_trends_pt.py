#!/usr/bin/env python3
"""Fetch Google Trends interest for Portugal seed keywords.

Outputs markdown to research/trends/ (or --out). Soft-fails on 429 with a stub note.
Usage:
  pip install -r requirements.txt
  python fetch_trends_pt.py
  python fetch_trends_pt.py --keywords "organizador de cozinha,comedouro automático"
"""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from pathlib import Path

DEFAULT_KEYWORDS = [
    "organizador de cozinha",
    "comedouro automático",
    "escova secadora",
    "esfregona rotativa",
    "fonte água gatos",
    "tapete de yoga",
    "massageador",
    "aspirador robô",
]


def iso_week_tag(d: dt.date | None = None) -> str:
    d = d or dt.date.today()
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def fetch_payload(keywords: list[str]) -> tuple[str, bool]:
    """Return (markdown_body, ok)."""
    try:
        from pytrends.request import TrendReq
    except ImportError:
        return (
            "_pytrends 未安装。运行: `pip install -r team/scripts/requirements.txt`_\n",
            False,
        )

    lines = [
        f"# Trends PT · {iso_week_tag()}",
        "",
        f"- 生成时间: {dt.datetime.now(dt.timezone.utc).isoformat()}",
        "- 地区: Portugal (PT)",
        "- 时间窗: today 12-m",
        "- 说明: 值为 Google 相对兴趣指数，**不是**绝对搜索量",
        "",
        "## 关键词兴趣（近 12 个月均值 / 最新）",
        "",
        "| keyword | mean | last | max |",
        "|---------|------|------|-----|",
    ]

    try:
        pytrends = TrendReq(hl="pt-PT", tz=0)
        # Google allows max 5 terms per compare; batch them
        means: dict[str, dict[str, float]] = {}
        for i in range(0, len(keywords), 5):
            batch = keywords[i : i + 5]
            pytrends.build_payload(batch, timeframe="today 12-m", geo="PT")
            df = pytrends.interest_over_time()
            if df is None or df.empty:
                for k in batch:
                    means[k] = {"mean": 0, "last": 0, "max": 0}
                continue
            for k in batch:
                if k not in df.columns:
                    means[k] = {"mean": 0, "last": 0, "max": 0}
                    continue
                s = df[k]
                means[k] = {
                    "mean": float(s.mean()),
                    "last": float(s.iloc[-1]),
                    "max": float(s.max()),
                }
        for k, v in means.items():
            lines.append(
                f"| {k} | {v['mean']:.1f} | {v['last']:.1f} | {v['max']:.1f} |"
            )
        lines.extend(
            [
                "",
                "## 下一步（给 A1）",
                "",
                "1. 对 mean/last 相对较高的词做 Amazon.es 红海检查",
                "2. 填 `templates/product-scorecard.md`",
                "3. 更新 `data/selection-board.csv`",
                "",
            ]
        )
        return "\n".join(lines), True
    except Exception as exc:  # noqa: BLE001 — soft fail for cron
        body = "\n".join(
            [
                f"# Trends PT · {iso_week_tag()} · FAILED",
                "",
                f"- 错误: `{type(exc).__name__}: {exc}`",
                "- 常见原因: Google 429 限流。改用 Amazon.es 榜单 + 种子词人工复核。",
                "- 种子词:",
                "",
            ]
            + [f"  - {k}" for k in keywords]
            + ["",]
        )
        return body, False


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--keywords",
        default=",".join(DEFAULT_KEYWORDS),
        help="Comma-separated keywords",
    )
    parser.add_argument(
        "--out",
        default="",
        help="Output markdown path",
    )
    args = parser.parse_args()
    keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
    body, ok = fetch_payload(keywords)

    repo_root = Path(__file__).resolve().parents[2]
    out = Path(args.out) if args.out else repo_root / "research" / "trends" / f"{iso_week_tag()}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(body, encoding="utf-8")
    print(f"Wrote {out} ok={ok}")
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
