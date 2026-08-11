FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY local_ai/ local_ai/
COPY data/ data/
COPY checkpoints/ checkpoints/

ENV AI_ENGINE=microgpt
EXPOSE 8000

CMD ["uvicorn", "local_ai.api:app", "--host", "0.0.0.0", "--port", "8000"]
