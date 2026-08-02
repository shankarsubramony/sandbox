FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 1000 appuser
COPY pyproject.toml /app/pyproject.toml
COPY libs /app/libs
COPY services/review /app/services/review
RUN pip install --no-cache-dir ".[dev]" && pip install --no-cache-dir -e .
USER appuser
ENV PYTHONPATH=/app:/app/libs:/app/services/review
ENV DATA_DIR=/data
ENV JWT_SECRET=dev-jwt-secret
ENV COORDINATOR_URL=http://coordinator:8009
ENV PROVIDER_API_KEYS=dev-provider-key
EXPOSE 8007
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8007", "--app-dir", "/app/services/review"]
