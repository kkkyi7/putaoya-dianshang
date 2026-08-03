#!/usr/bin/env python3
"""Render a minimal A1 scout weekly report from trends markdown + stub candidates.

Intended to be called by n8n Execute Command / local cron after fetch_trends_pt.py.
"""

from __future__ import annotations

import argparse
import datetime as dt
from pathlib import Path


def iso_week_tag(d: dt.date | None = None) -> str:
    d = d or dt.date.today()
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


TEMPLATE = """# 选品情报周报 · {week}

**生成方**: A1 scout pipeline (script)  
**日期**: {date}

## Trends 摘要

见: `{trends_rel}`

## 本周建议动作

1. 打开 Trends 文件，挑 mean/last 相对高的 5 个词
2. 去 Amazon.es / Worten 做红海与差评采矿
3. 填 3 张 `templates/product-scorecard.md`
4. 更新 `data/selection-board.csv` 状态列

## 候选占位（由 LLM 节点或人工填写）

| # | 品名 | 为什么 | 合规粗判 | 下一步 |
|---|------|--------|----------|--------|
| 1 |  |  | G/Y/R |  |
| 2 |  |  | G/Y/R |  |
| 3 |  |  | G/Y/R |  |

## 人审门

- [ ] 类目仍在合伙人边界内
- [ ] 无编造绝对搜索量
- [ ] 红灯品未进入 Top3
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--trends", required=True, help="Path to trends md")
    parser.add_argument("--out", default="", help="Output report path")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parents[2]
    week = iso_week_tag()
    trends_path = Path(args.trends)
    out = (
        Path(args.out)
        if args.out
        else repo_root / "research" / "trends" / f"{week}-scout-report.md"
    )
    try:
        rel = trends_path.resolve().relative_to(repo_root)
    except ValueError:
        rel = trends_path

    body = TEMPLATE.format(
        week=week,
        date=dt.date.today().isoformat(),
        trends_rel=rel.as_posix(),
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(body, encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
