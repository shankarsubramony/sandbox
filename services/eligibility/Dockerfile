FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 1000 appuser
COPY pyproject.toml /app/pyproject.toml
COPY libs /app/libs
COPY services/eligibility /app/services/eligibility
RUN pip install --no-cache-dir ".[dev]" && pip install --no-cache-dir -e .
USER appuser
ENV PYTHONPATH=/app:/app/libs:/app/services/eligibility
ENV DATA_DIR=/data
ENV PBM_BASE_URL=http://mock-pbm:8101
ENV PROVIDER_API_KEYS=dev-provider-key
EXPOSE 8005
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8005", "--app-dir", "/app/services/eligibility"]
