FROM python:3.12-slim

WORKDIR /app

RUN useradd --create-home --uid 1000 appuser

COPY pyproject.toml /app/pyproject.toml
COPY libs /app/libs
COPY services/intake /app/services/intake
COPY config /app/config

RUN pip install --no-cache-dir ".[dev]" && \
    pip install --no-cache-dir -e .

USER appuser

ENV PYTHONPATH=/app:/app/libs:/app/services/intake
ENV DATA_DIR=/data
ENV PROVIDER_API_KEYS=dev-provider-key
ENV SERVICE_NAME=intake-service

EXPOSE 8001

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--app-dir", "/app/services/intake"]
