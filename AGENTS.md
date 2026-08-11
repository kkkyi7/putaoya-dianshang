## Deploy Configuration (configured by /setup-deploy)
- Platform: Custom Docker deployment on DediOne with Cloudflare Quick Tunnel
- Production URL: https://catering-selections-ada-glasgow.trycloudflare.com
- Deploy workflow: Manual SSH deploy from `main`
- Deploy status command: `ssh root@DediOne "docker ps --filter name=portugal-commerce-agent"`
- Merge method: Direct push to `main` as requested by the repository owner
- Project type: Streamlit web app
- Post-deploy health check: https://catering-selections-ada-glasgow.trycloudflare.com/_stcore/health

### Custom deploy hooks
- Pre-merge: `python -m unittest discover -s team/mvp -p "test_*.py" -v`
- Deploy trigger: Pull `main`, build `team/mvp/Dockerfile`, and recreate the app container
- Deploy status: Confirm both `portugal-commerce-agent` and `portugal-commerce-tunnel` are running
- Health check: Public `/_stcore/health` must return HTTP 200 and `ok`

Quick Tunnel URLs are temporary and may change when the tunnel container is recreated. Never commit `/etc/portugal-agent.env`, access passwords, provider API keys, SSH private keys, or tunnel credentials.
