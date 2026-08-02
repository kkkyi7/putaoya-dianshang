# putaoya-dianshang · 葡萄牙电商

中国商品 → 葡萄牙 / 伊比利亚 B2C 电商项目知识库与 AI 赋能包。

> 角色约定：**合伙人**负责店铺、供应链、投放预算与合规主体；**AI 侧**负责选品情报、内容/广告流水线、Agent 编排与本地化产出。

## 文档导航

| 路径 | 内容 |
|------|------|
| [docs/00-overview.md](docs/00-overview.md) | 项目总览、目标与分工 |
| [docs/01-market-china-to-portugal.md](docs/01-market-china-to-portugal.md) | 中葡贸易/渠道、谁在卖、怎么卖 |
| [docs/02-product-research.md](docs/02-product-research.md) | Google Trends 选品方法与葡品类事实 |
| [docs/03-social-and-growth.md](docs/03-social-and-growth.md) | 葡萄牙社媒优先级与增长路径 |
| [docs/04-ai-team.md](docs/04-ai-team.md) | AI 团队架构、可复用开源栈 |
| [docs/05-gotchas.md](docs/05-gotchas.md) | 容易忽略但关键的点 |
| [docs/06-two-week-plan.md](docs/06-two-week-plan.md) | 两周落地计划 |
| [docs/partner-sop-onepager.md](docs/partner-sop-onepager.md) | 合伙人一页 SOP |
| [checklists/](checklists/) | 上架/合规/测款清单 |
| [templates/](templates/) | Sheet 表头、选品卡、作战包模板 |
| [agents/](agents/) | 7 Agent 角色说明与提示词骨架 |
| [research/](research/) | 调研原始笔记与来源 |

## 快速结论（一页）

1. **渠道**：冷启动优先 Amazon.es / 本土平台测需求；独立站 + IG/TikTok 种草并行；支付务必 MB Way。
2. **选品**：Google Trends（葡语 + Shopping）+ 服美妆/家居/宠物等本地强类目；中高客单靠「可演示 + 差异套装」，不硬刚 Temu 纯低价。
3. **C 端体量**：Shein / Temu / AliExpress 是中国货进葡消费者的主通道；B2B 采购代表如 JOINCO。
4. **AI**：Grok Build 用于**写代码/改站**，不是电商业务组织；业务层用 Hermes + CrewAI/n8n + 角色模板最快。
5. **红线**：EORI/VAT/CE/欧代、退货、人机审批、葡语质检。

## 仓库约定

- 只沉淀**可复用文档与模板**，不放密钥、客户隐私、未脱敏财务。
- 调研日期与来源写在 `research/` 对应笔记 frontmatter。
- 大改文档时更新本 README 导航表。

## 状态

- 初始化调研入库：2026-08-02
- 下一步候选：pytrends 自动周报 / Hermes skill `portugal-product-research` / 样板品作战包
