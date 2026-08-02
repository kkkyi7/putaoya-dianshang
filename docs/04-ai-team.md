# 04 · AI 团队与可复用栈

## 1. 原则

- **快 + 准**：优先复用开源/现成编排，不从 0 造中台  
- **人机门**：花钱、上架、对外内容必须人工确认  
- **单一事实源**：Sheet/Notion 为唯一库存与选品真相  

## 2. Grok Build 能不能直接用？

**可以复用，但定位要正确。**

| 是 | 否 |
|----|-----|
| 开源编码 Agent 平台（TUI / ACP / headless / skills / MCP） | 开箱即用的电商选品/投放组织 |
| 适合：改 Shopify、写爬虫、接 API、建站 | 不适合：当作「店长+美工+投放」业务 OS |

仓库参考：https://github.com/xai-org/grok-build  

## 3. 推荐分层

| 层 | 工具 | 用途 |
|----|------|------|
| 调研与编排（已有） | **Hermes** | 调研、skill、cron、电脑操作、出作战包 |
| 编码 | Grok Build / Claude Code / Codex | 建站、自动化脚本 |
| 多角色业务 | **CrewAI** 或 Hermes 多会话 + 角色 md | 选品/文案/分镜协作 |
| 胶水与定时 | **n8n**（可自托管） | Trends 周报、同步表、触发生成 |
| 中文电商 Agent 原型 | OpenClaw 系 ecommerce-agents / ecommerce-agent-ops | 抄角色 SOUL/职责，勿盲信星数 |
| 内容 cron 小队 | BrandCrew 类 | Telegram 审批流可改编为 IG/TikTok |

X 圈常见 TikTok 电商情报向组合：选品数据工具（如 Kalodata 等）+ 多 Agent 分工 + 视频生成 + **人工放量**。葡市场必须叠加 **Trends.pt + Amazon.es + 本地价锚**。

## 4. 最小 7 Agent 编制

详见 `agents/README.md`。

| # | 角色 | 输出 | 人审 |
|---|------|------|------|
| 1 | 选品情报 | 10→3 推荐卡 | 是 |
| 2 | 供应链/到岸成本 | landed cost、毛利 | 是 |
| 3 | 合规风控 | 红黄绿 | 是 |
| 4 | 葡语文案 | 标题/详情/广告 | 抽检 |
| 5 | 短视频编导 | 10 条分镜+口播 | 抽检 |
| 6 | 素材工厂 | 图/视频初稿 | 是 |
| 7 | 投放分析 | 停投/放量/改角 | 是 |

AI 侧 = 总编排 + 质量门；合伙人 = 选 3 推 1、下单、开广告。

## 5. 可引用仓库（调研时点）

- CrewAI: https://github.com/crewAIInc/crewAI  
- ecommerce-agents (OpenClaw 示例): https://github.com/TWO-ICE/ecommerce-agents  
- ecommerce-agent-ops: https://github.com/nekuloZ/ecommerce-agent-ops  
- BrandCrew: https://github.com/E-mmanuelM/brandcrew  
- Docker compose-for-agents CrewAI marketing demo  

使用前检查 License、维护状态与是否含密钥模板。

## 6. 与本仓库关系

- `agents/*.md`：角色与提示词骨架  
- `templates/*`：作战包与表头  
- 未来可加 `skills/` 或链到本机 Hermes skills（路径写在 research 笔记，不强制进仓）
