# 路线图 · 葡萄牙电商 AI 团队

> 完整计划正文在本地 Cursor Plans；本文件是仓库内可版本管理的摘要。  
> 铁律：**系统每升一级，必须用真实业务交付物验收。**

## 目标三层

1. 生意：中国 → 葡萄牙 B2C 做成  
2. 手段：独创可复用的电商 AI 团队  
3. 学习：边做边学 agent 编排（n8n 为主）

## 技术栈

| 层 | 选型 |
|----|------|
| 编排 | n8n 自托管（Docker） |
| 角色 | `agents/*.md` → n8n AI Agent 节点 |
| 个性化脚本 | `team/scripts/`（少量 Python，AI 代写） |
| 事实源 | 本 GitHub 仓库 |
| 观察名单 | pi-agent / CrewAI（M4 后再评） |

## 里程碑状态

| ID | 名称 | 验收物 | 状态 |
|----|------|--------|------|
| M0 | 纸上跑通 | `battle-packs/2026-W32-organizador-cozinha/` + `team/docs/job-specs.md` | **Done 2026-08-03** |
| M1 | A1 上岗 | n8n 冒烟 + scout 工作流/脚本可运行 | Scaffolded（待你填 API 凭据启用） |
| M2 | 一键作战包 | 流水线骨架 + runbook；第 3 份包由流水线出 | Scaffolded |
| M3 | 合伙人周循环 | 回流表单 + A7 工作流 + runbook | Scaffolded |
| M4 | 稳态进化 | 黑白名单自动更新 / 新角色 | 未开始 |

## 下一步（你侧）

1. 把 `battle-packs/.../partner-questions.md` 发给合伙人  
2. 按 `team/runbooks/m1-n8n-setup.md` 启动 n8n 并导入 smoke 工作流  
3. 填 LLM / GitHub 凭据后启用 A1 周报  

## 不做

- M0–M3 不自研电商中台  
- 不同时上两个编排平台  
- 不追框架热点换底座  
