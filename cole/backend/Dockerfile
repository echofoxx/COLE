FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

COPY pyproject.toml ./
RUN pip install --upgrade pip && \
    pip install fastapi "uvicorn[standard]" "sqlalchemy>=2.0" "pydantic>=2.6" \
        pydantic-settings passlib python-multipart psycopg2-binary

COPY app ./app
COPY tests ./tests

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
