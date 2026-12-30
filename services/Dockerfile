# API (FastAPI serving layer), seed and meter simulator.
FROM python:3.11-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONPATH=/app
COPY services/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt
WORKDIR /app
COPY gridguard /app/gridguard
COPY api /app/api
COPY simulator /app/simulator
