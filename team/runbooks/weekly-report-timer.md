# Runbook · 周一选品周报定时器

## 目标

DediOne 上每周一自动生成一份选品周报，写入共享目录，Streamlit「周报档案」页可直接阅读和下载。不启用 n8n，不重建隧道容器。

## 时区

- cron：`0 13 * * 1`（周一 13:00 UTC）
- 约等于中国时间周一 21:00，美国西岸周一 06:00
- 改时间只改 cron 行，不必改代码

## 一次性安装

SSH 登录后执行：

```bash
mkdir -p /opt/portugal-agent/reports
chown 10001:10001 /opt/portugal-agent/reports
```

重建应用容器时增加报告目录挂载，**不要**动 `portugal-commerce-tunnel`：

```bash
cd /path/to/putaoya-dianshang
git pull origin main
docker build -f team/mvp/Dockerfile -t portugal-commerce-agent .
docker rm -f portugal-commerce-agent
docker run -d --restart unless-stopped \
  --name portugal-commerce-agent \
  --env-file /etc/portugal-agent.env \
  -e REPORT_DIR=/app/reports \
  -v /opt/portugal-agent/reports:/app/reports \
  -p 127.0.0.1:8501:8501 \
  portugal-commerce-agent
```

安装 cron。镜像的默认入口是 Streamlit，一次性任务必须覆盖入口：

```bash
cat >/etc/cron.d/portugal-weekly-report <<'EOF'
0 13 * * 1 root docker run --rm --entrypoint python --env-file /etc/portugal-agent.env -e REPORT_DIR=/app/reports -v /opt/portugal-agent/reports:/app/reports portugal-commerce-agent team/mvp/weekly_report.py >> /var/log/portugal-weekly-report.log 2>&1
EOF
chmod 644 /etc/cron.d/portugal-weekly-report
```

## 手动验证

立刻跑一次，不改 cron：

```bash
docker run --rm --entrypoint python \
  --env-file /etc/portugal-agent.env \
  -e REPORT_DIR=/app/reports \
  -v /opt/portugal-agent/reports:/app/reports \
  portugal-commerce-agent \
  team/mvp/weekly_report.py
ls -l /opt/portugal-agent/reports
```

应看到 `weekly-report-latest.md` 和 `weekly-report-YYYY-Www.md`。然后打开演示地址，切到「周报档案」。

## 改时间

编辑 `/etc/cron.d/portugal-weekly-report` 的五段时间字段。例如改成周一 06:00 UTC：

```
0 6 * * 1 root docker run --rm --entrypoint python ...
```

## 失败时

1. `tail -n 50 /var/log/portugal-weekly-report.log`
2. 没有模型密钥时仍应产出确定性周报；只有 Trends 或模型失败才会降级，不应整份缺席
3. 确认 `/opt/portugal-agent/reports` 对 uid 10001 可写
4. 确认应用容器带了同一卷：`docker inspect portugal-commerce-agent --format '{{json .Mounts}}'`
