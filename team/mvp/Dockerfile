FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY team/scripts/requirements.txt team/scripts/requirements.txt
COPY team/mvp/requirements.txt team/mvp/requirements.txt
RUN pip install --no-cache-dir -r team/mvp/requirements.txt

COPY . .

RUN useradd --create-home --uid 10001 appuser \
    && chown -R appuser:appuser /app
USER appuser

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8501/_stcore/health', timeout=3)"

ENTRYPOINT ["python", "-m", "streamlit", "run", "team/mvp/app.py", "--server.address=0.0.0.0", "--server.port=8501", "--server.headless=true"]
