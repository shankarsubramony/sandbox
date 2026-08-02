FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 1000 appuser
COPY pyproject.toml /app/pyproject.toml
COPY libs /app/libs
COPY services/prior_auth /app/services/prior_auth
COPY config /app/config
RUN pip install --no-cache-dir ".[dev]" && pip install --no-cache-dir -e .
USER appuser
ENV PYTHONPATH=/app:/app/libs:/app/services/prior_auth
ENV DATA_DIR=/data
ENV RULES_DIR=/app/config/rules
ENV PA_AUTO_APPROVE_SECONDS=30
ENV PROVIDER_API_KEYS=dev-provider-key
EXPOSE 8006
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8006", "--app-dir", "/app/services/prior_auth"]
