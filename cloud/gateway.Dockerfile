FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CLAIM_MODEL=Qwen2.5-0.5B-Instruct CLAIM_LLAMA_URL=http://model.railway.internal:8080
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY claims/flow.py claims/__init__.py ./claims/
COPY cloud/gateway.py .
USER 1000
EXPOSE 8000
CMD ["python","-m","uvicorn","gateway:app","--host","0.0.0.0","--port","8000","--no-access-log","--workers","1"]
