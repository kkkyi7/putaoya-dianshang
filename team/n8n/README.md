# n8n 工作流导入

1. 打开 http://localhost:5678 （见 `../runbooks/m1-n8n-setup.md`）  
2. Workflows → **Import from File**  
3. 建议顺序：

| 文件 | 用途 |
|------|------|
| `workflows/01-smoke-test.json` | 冒烟，先跑这个 |
| `workflows/02-a1-scout-weekly.json` | A1 周一选品情报 |
| `workflows/03-battle-pack-pipeline.json` | M2 作战包骨架（需在 UI 补 AI/审批节点） |
| `workflows/04-a7-sunday-review.json` | M3 周日复盘 + metrics webhook |

导入后务必：**绑定凭据**、按节点 Notes 调整表达式、先 Manual 执行再开 cron。
