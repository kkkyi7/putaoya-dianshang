# putaoya-dianshang · 葡萄牙电商 AI 团队总部

中国商品 → 葡萄牙 / 伊比利亚 B2C。  
本仓库既是**生意知识库**，也是**AI 数字员工的源代码与产出档案**。

> 角色约定：**合伙人**负责店铺、供应链、投放预算与合规主体；**AI 侧**负责选品情报、内容/广告流水线、Agent 编排与本地化产出。

## 当前进度（2026-08-13）

| 里程碑 | 状态 |
|--------|------|
| **M0** 人肉跑通第一份作战包 | ✅ `battle-packs/2026-W32-organizador-cozinha/` |
| **M1** n8n + A1 选品情报员 | 🧱 脚手架已就绪 → `team/runbooks/m1-n8n-setup.md` |
| **M2** 一键作战包流水线 | 🧱 骨架已就绪 → `team/runbooks/m2-pipeline.md` |
| **M3** 合伙人周循环 + A7 | 🧱 表单/工作流已就绪 → `team/runbooks/m3-partner-loop.md` |
| **可用 MVP** 合伙人 Agent + 选品决策台 | ✅ 11 维评分含供应链门禁；手动台无 Key 可用 → `team/mvp/README.md` |
| **周一周报** 自动出选品报告 | ✅ 生成器 + 档案页；服务器 cron 见 `team/runbooks/weekly-report-timer.md` |

路线图摘要：[docs/roadmap.md](docs/roadmap.md)

## 今天可演示的版本

```powershell
.\team\mvp\run.ps1
```

打开 `http://localhost:8501`，默认进入面向朋友的“合伙人 Agent”；切换到手动决策台后，无模型也能使用；「周报档案」阅读每周一自动生成的选品周报。不启动服务时也可直接打开或转发 [合伙人离线预览](team/mvp/partner-preview.html)。首次演示可照着 [三分钟话术](team/mvp/partner-demo.md) 操作，设计取舍见 [GitHub 电商智能体对照](team/mvp/github-benchmark.md)。

## 本周作战包（样板品）

**推荐实测**：可扩展厨柜收纳套装（合规绿灯 / 内容强 / 建议挂牌 34,90€）  
完整文件：[battle-packs/2026-W32-organizador-cozinha/battle-pack.md](battle-packs/2026-W32-organizador-cozinha/battle-pack.md)  
合伙人请先填：[partner-questions.md](battle-packs/2026-W32-organizador-cozinha/partner-questions.md)

## 文档导航

| 路径 | 内容 |
|------|------|
| [docs/00-overview.md](docs/00-overview.md) | 项目总览、目标与分工 |
| [docs/01-market-china-to-portugal.md](docs/01-market-china-to-portugal.md) | 中葡贸易/渠道 |
| [docs/02-product-research.md](docs/02-product-research.md) | Google Trends 选品方法 |
| [docs/03-social-and-growth.md](docs/03-social-and-growth.md) | 社媒与增长 |
| [docs/04-ai-team.md](docs/04-ai-team.md) | AI 团队架构（参考） |
| [docs/05-gotchas.md](docs/05-gotchas.md) | 坑点 |
| [docs/06-two-week-plan.md](docs/06-two-week-plan.md) | 早期两周计划（参考） |
| [docs/roadmap.md](docs/roadmap.md) | **现行里程碑** |
| [docs/partner-sop-onepager.md](docs/partner-sop-onepager.md) | 合伙人一页 SOP |
| [agents/](agents/) | 7 Agent 角色提示词 |
| [templates/](templates/) | 评分卡 / 作战包 / 表头 |
| [checklists/](checklists/) | 上架 / 合规 / 测款 |
| [battle-packs/](battle-packs/) | 每周作战包产出 |
| [data/](data/) | 选品看板 / 成本 / 实验 CSV |
| [team/](team/) | **n8n、脚本、runbook、岗位说明书** |
| [research/](research/) | 调研笔记与 Trends 周报 |

## 快速结论

1. **渠道**：冷启动优先 Amazon.es 测需求；独立站需 MB Way。  
2. **选品**：Trends（葡语）+ 榜单；中高客单靠可演示与套装，不硬刚 Temu。  
3. **AI**：n8n 编排 + 仓库角色卡；**不**把编码 Agent 当店长 OS。  
4. **红线**：EORI/VAT/CE/欧代；人机审批；葡语质检。

## 启动 AI 团队底座（M1）

```powershell
cd team
Copy-Item .env.example .env   # 改密码
docker compose --env-file .env up -d
# 打开 http://localhost:5678 导入 team/n8n/workflows/01-smoke-test.json
```

详见 [team/runbooks/m1-n8n-setup.md](team/runbooks/m1-n8n-setup.md)。

## 仓库约定

- 只沉淀可复用文档、模板、工作流与脱敏产出；**不放密钥、隐私、未脱敏财务**。  
- 大改时更新本 README 导航表与 `docs/roadmap.md`。

## 状态

- 初始化调研入库：2026-08-02  
- M0 样板作战包：2026-08-03  
- 供应链评分与周一自动周报：2026-08-13
- 下一步：合伙人补齐证件/平台信息；周六用周报/决策台演示价值
