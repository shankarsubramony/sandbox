FROM python:3.12-slim
WORKDIR /app
COPY mocks/pbm/app /app/app
COPY pyproject.toml /app/pyproject.toml
RUN pip install fastapi uvicorn pydantic
ENV PYTHONPATH=/app
EXPOSE 8101
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8101"]
