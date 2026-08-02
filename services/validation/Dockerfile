FROM python:3.12-slim

WORKDIR /app

RUN useradd --create-home --uid 1000 appuser

COPY pyproject.toml /app/pyproject.toml
COPY libs /app/libs
COPY services/validation /app/services/validation
COPY config /app/config

RUN pip install --no-cache-dir ".[dev]" && \
    pip install --no-cache-dir -e .

USER appuser

ENV PYTHONPATH=/app:/app/libs:/app/services/validation
ENV DATA_DIR=/data
ENV RULES_DIR=/app/config/rules
ENV PROVIDER_API_KEYS=dev-provider-key
ENV SERVICE_NAME=validation-service

EXPOSE 8003

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8003", "--app-dir", "/app/services/validation"]
