# Runbook · M1 安装 n8n 并跑通冒烟

## 目标

常开机器上 Docker 启动 n8n，导入 `01-smoke-test.json`，手动执行成功。

## 前置

- Docker Desktop 已安装并运行
- 本仓库已 clone
- 准备好 LLM API Key（OpenAI 兼容即可）与 GitHub PAT（`repo` 权限）

## 步骤

1. 复制环境文件：

```powershell
cd C:\cursor\putaoya-dianshang\team
Copy-Item .env.example .env
# 编辑 .env：改掉 N8N_BASIC_AUTH_PASSWORD
```

2. 启动：

```powershell
docker compose --env-file .env up -d
```

3. 浏览器打开 http://localhost:5678 ，用 `.env` 里的账号登录，完成 n8n owner 初始化。

4. 导入工作流：  
   **Workflows → Import from File**  
   选择 `team/n8n/workflows/01-smoke-test.json` → Execute → 应看到 `putaoya-dianshang n8n smoke ok`。

5. 在 n8n **Credentials** 中添加：
   - OpenAI / 兼容 API（供后续 Agent 节点）
   - GitHub（供 A1/A7 写回仓库）

6. 导入 `02-a1-scout-weekly.json`：
   - 绑定凭据
   - 若 Docker 内无 Python，改为在 **宿主机** 跑脚本（见下）再只保留 LLM+GitHub 节点

### Windows 推荐：宿主机跑 Trends 脚本

```powershell
cd C:\cursor\putaoya-dianshang
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r team\scripts\requirements.txt
python team\scripts\fetch_trends_pt.py
python team\scripts\render_scout_report.py --trends research\trends\$(Get-Date -UFormat %G-W%V).md
```

用任务计划程序每周一跑上述命令；n8n 只负责 LLM 润色 + GitHub commit + 通知。

## 验收

- [ ] n8n 容器 `Up`
- [ ] Smoke 工作流绿
- [ ]（可选）Trends 脚本写出 `research/trends/YYYY-Www.md`
- [ ] A1 工作流能手动跑通到「生成备注」（GitHub 节点可先 Disable）

## 你学到什么

Docker Compose、n8n 凭据、cron、把脚本产物交给 LLM 节点。
