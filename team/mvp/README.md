# Portugal Commerce Copilot · v0.1

今天可演示、可计算、可下载报告的葡萄牙电商 Agent Harness。默认进入目标驱动模式：用户只给目标，模型从动态工具注册表中自主选择、执行并观察结果；同时保留无模型也能用的手动决策台。

## 一键运行

在 PowerShell 执行：

```powershell
cd C:\cursor\putaoya-dianshang
.\team\mvp\run.ps1
```

浏览器打开 `http://localhost:8501`。第一次运行会在项目 `.venv` 中安装 Streamlit。

不启动服务也可以直接双击打开 `partner-preview.html`，或把它作为离线演示页面分享。打印时选择“另存为 PDF”即可导出 PDF。

## 没有 API Key 也能做什么

- 读取仓库当前 Top3 候选；
- 修改采购、物流、售价、平台费、广告与退货假设；
- 自动计算葡萄牙 23% IVA、贡献毛利和保本售价；
- 执行合规红灯、负毛利、11 维评分和 MOQ 首批资金门禁；
- 查看供应链快照：起订量、交期、供应商状态、首批资金占用；
- 输出 pt-PT 上架草稿和开测待确认清单；
- 下载 Markdown 报告。

手动决策台可以刷新 Google Trends；Agent 模式不依赖按钮，会按目标自行决定是否调用工具。Trends 遇到 429 时会明确记录失败并退回已有证据，不会阻断其他评估。

## 电商 Agent 能做什么

- 用自然语言比较当前 Top3；
- 通过开放网页搜索在仓库之外发现动态候选，不再被当前 3 个 SKU 限制；
- 在完整评估目标中自主调用 Google Trends PT 补需求证据；
- 在 Top3 之外提出明确标注为“待验证假设”的新品方向；
- 拿到采购价和目标售价后，对任意新品做不写回仓库的临时测算；
- 自主选择选品、成本模拟和报告工具；
- 回答“采购涨价后还能不能做”一类条件问题；
- 把结论解释成可直接执行的下一步；
- 明确标记估算和仍待确认的事实。

“仓库候选池”和“开放机会发现”是两层：前者是团队已录入、可审计的数据；后者不会被当前 Top3 限制，但在补齐需求、竞品、供应商和合规证据前，不能冒充正式推荐。

Agent 只能分析和生成报告，不能自动采购、上架、投放或付款。模型必须支持 OpenAI tool/function calling。

界面不依赖快捷按钮触发流程。可以直接输入高层目标，例如：

> 完整评估当前 Top3。自己判断需要哪些证据，需求证据不足时查 Google Trends，结合毛利和合规给测试顺序，并列出开测前必须补齐的事实。

也可以要求开放发现：

> 不要把仓库候选当作终点。开放搜索葡萄牙市场，找 3 个仓库外的新候选；至少从两个角度搜索，提取 pt-PT 关键词后查 Google Trends，最后说明还缺哪些成本与合规事实。

开放搜索优先使用 `ddgs` 的多搜索源能力，不需要额外搜索 Key；失败时会尝试无依赖的 DuckDuckGo HTML 降级。搜索结果只作为候选线索，不能直接冒充销量、趋势或合规事实。

当前默认按 DeepSeek 官方接口配置：

- Base URL：`https://api.deepseek.com`
- 模型：`deepseek-v4-flash`
- DeepSeek V4 默认思考模式会在本流程中关闭，以降低延迟并避免保存推理文本。

密钥只粘贴到页面左侧密码框，不要写入仓库、截图或聊天记录。也可在启动前设置 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL` 和 `DEEPSEEK_MODEL` 环境变量。

第一次展示时，可直接照着 [partner-demo.md](partner-demo.md) 的三分钟话术操作。

## 可选 LLM 增强

左侧可临时填写 OpenAI 兼容 API Key、Base URL 和模型。LLM 只改写摘要，不参与金额计算和合规决策，也不能自动上架或花钱。

也可在启动 PowerShell 前设置环境变量：

```powershell
$env:DEEPSEEK_API_KEY="在本机安全粘贴新密钥"
$env:DEEPSEEK_BASE_URL="https://api.deepseek.com"
$env:DEEPSEEK_MODEL="deepseek-v4-flash"
```

## 验证

```powershell
.\.venv\Scripts\python.exe -m unittest team\mvp\test_copilot.py -v
```

重新生成离线预览和示例报告：

```powershell
.\.venv\Scripts\python.exe team\mvp\export_partner_preview.py
```

本地生成一期周报（写入仓库根目录 `reports/`，该目录不入库）：

```powershell
.\.venv\Scripts\python.exe team\mvp\weekly_report.py
```

核心算法在 `copilot.py`，界面在 `app.py`。v0.1 不连接真实店铺，不自动采购、不自动投放。

## Docker 与无域名演示部署

从仓库根目录构建：

```bash
docker build -f team/mvp/Dockerfile -t portugal-commerce-agent .
docker run -d --restart unless-stopped \
  --name portugal-commerce-agent \
  --env-file /etc/portugal-agent.env \
  -e REPORT_DIR=/app/reports \
  -v /opt/portugal-agent/reports:/app/reports \
  -p 127.0.0.1:8501:8501 \
  portugal-commerce-agent
```

`/etc/portugal-agent.env` 至少配置 `APP_ACCESS_PASSWORD`；可选配置 `DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL`、`DEEPSEEK_MODEL` 和 `FIRST_BATCH_BUDGET_EUR`（默认 500）。服务端 API Key 不会渲染到浏览器密码框。周一自动周报见 [weekly-report-timer.md](../runbooks/weekly-report-timer.md)。

没有域名时，可用 Cloudflare Quick Tunnel 为内部演示生成临时 HTTPS 地址：

```bash
docker run -d --restart unless-stopped --network host \
  --name portugal-commerce-tunnel \
  cloudflare/cloudflared:latest tunnel --no-autoupdate \
  --url http://127.0.0.1:8501
```

从 `docker logs portugal-commerce-tunnel` 读取 `https://*.trycloudflare.com` 地址。Quick Tunnel 只用于演示，重启后 URL 可能变化。
