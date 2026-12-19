FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN python -m pip install --no-cache-dir -r requirements.txt && useradd -m desk && mkdir -p /app/storage && chown desk:desk /app/storage
COPY accounts.py conversation.py embeddings.py app.py providers.py engine.py index.html ./
COPY assets assets
USER desk
CMD ["python","-m","uvicorn","app:app","--host","0.0.0.0","--port","8022"]
