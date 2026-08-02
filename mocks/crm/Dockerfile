FROM python:3.12-slim
WORKDIR /app
COPY mocks/crm/app /app/app
RUN pip install fastapi uvicorn pydantic
ENV PYTHONPATH=/app
EXPOSE 8104
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8104"]
