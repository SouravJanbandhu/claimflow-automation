FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CLAIM_DB=/data/claims.db
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m runner && mkdir /data && chown runner /data
COPY claims claims
USER runner
EXPOSE 8765
HEALTHCHECK --interval=15s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8765/health')"
CMD ["python","-m","uvicorn","claims.api:app","--host","0.0.0.0","--port","8765"]
