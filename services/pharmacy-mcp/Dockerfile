FROM python:3.12-slim
WORKDIR /app
RUN useradd --create-home --uid 1000 appuser
COPY pyproject.toml /app/pyproject.toml
COPY libs /app/libs
COPY services/pharmacy-mcp /app/services/pharmacy-mcp
COPY config /app/config
RUN pip install --no-cache-dir ".[dev]" && pip install --no-cache-dir -e .
USER appuser
ENV PYTHONPATH=/app:/app/libs:/app/services/pharmacy-mcp
EXPOSE 8011
CMD ["python", "/app/services/pharmacy-mcp/app/main.py"]
