FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 1000 appuser
COPY pyproject.toml /app/pyproject.toml
COPY libs /app/libs
COPY services/shipping /app/services/shipping
RUN pip install --no-cache-dir ".[dev]" && pip install --no-cache-dir -e .
USER appuser
ENV PYTHONPATH=/app:/app/libs:/app/services/shipping
ENV DATA_DIR=/data
ENV CRM_BASE_URL=http://mock-crm:8104
ENV PROVIDER_API_KEYS=dev-provider-key
EXPOSE 8008
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8008", "--app-dir", "/app/services/shipping"]
