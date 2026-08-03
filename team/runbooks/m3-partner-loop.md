# Runbook · M3 合伙人周循环

## 目标

合伙人真实跑完：周一收包 → 周三上架开测 → 周日收复盘。

## 交付渠道（选一）

1. **Telegram Bot**（推荐自动化）：n8n Telegram 节点推送作战包链接  
2. **WhatsApp**：Business 捷径，前期可人肉转发 GitHub 链接  
3. **微信**：人肉转发 `battle-pack.md` 导出 PDF/链接  

## 数据回流

合伙人填写：`team/forms/partner-metrics.md`（或同等表单）。

提交方式任选：

- POST 到 n8n Webhook：`/webhook/partner-metrics`（见工作流 `04-a7-sunday-review.json`）
- 或直接改 `data/experiments.csv` 并发消息给你

字段：`spend, impressions, clicks, carts, orders, cac, return_rate, notes`

## 周日 A7

1. 导入并启用 `04-a7-sunday-review.json`  
2. 绑定 LLM + GitHub  
3. 报告写入 `battle-packs/reviews/YYYY-MM-DD-a7.md`  
4. 你审核后再把结论发给合伙人（预算相关必须人审）

## 验收

- [ ] 合伙人能指出「本周测哪个」而无需问流程  
- [ ] 至少一次完整周循环（可小预算）  
- [ ] 复盘结论回写黑白名单（`data/selection-board.csv` status）
