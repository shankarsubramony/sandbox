FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 1000 appuser
COPY pyproject.toml /app/pyproject.toml
COPY libs /app/libs
COPY services/coordinator /app/services/coordinator
COPY config /app/config
RUN pip install --no-cache-dir ".[dev]" && pip install --no-cache-dir -e .
USER appuser
ENV PYTHONPATH=/app:/app/libs:/app/services/coordinator
ENV DATA_DIR=/data
ENV SERVICES_CONFIG=/app/config/services.json
ENV PROVIDER_API_KEYS=dev-provider-key
ENV SERVICE_API_KEYS=dev-service-key
ENV PA_WAIT_TIMEOUT_SECONDS=45
EXPOSE 8009
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8009", "--app-dir", "/app/services/coordinator"]
