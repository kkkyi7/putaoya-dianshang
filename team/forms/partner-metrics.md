# 合伙人测款数据回流表

复制填写后发回 AI 侧，或 POST JSON 到 n8n Webhook `partner-metrics`。

## 表格

| 字段 | 值 |
|------|-----|
| experiment_id | |
| sku_id | |
| start | |
| end | |
| budget_eur | |
| spend_eur | |
| impressions | |
| clicks | |
| ctr | |
| carts_or_landing | |
| orders | |
| cac_eur | |
| return_rate | |
| platform | |
| notes | |

## JSON 示例

```json
{
  "experiment_id": "W32-001",
  "sku_id": "ORG-KIT-EXPAND-01",
  "start": "2026-08-05",
  "end": "2026-08-12",
  "budget_eur": 150,
  "spend_eur": 120,
  "impressions": 40000,
  "clicks": 800,
  "carts_or_landing": 40,
  "orders": 6,
  "cac_eur": 20,
  "return_rate": 0.05,
  "platform": "amazon.es",
  "notes": ""
}
```
