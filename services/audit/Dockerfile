FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 1000 appuser
COPY pyproject.toml /app/pyproject.toml
COPY libs /app/libs
COPY services/audit /app/services/audit
RUN pip install --no-cache-dir ".[dev]" && pip install --no-cache-dir -e .
USER appuser
ENV PYTHONPATH=/app:/app/libs:/app/services/audit
ENV DATA_DIR=/data
ENV SERVICE_API_KEYS=dev-service-key
ENV AUDIT_SIGNING_KEY=dev-audit-signing-key
EXPOSE 8010
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8010", "--app-dir", "/app/services/audit"]
