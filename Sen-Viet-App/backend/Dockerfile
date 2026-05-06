FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_DIR=/srv/data

WORKDIR /srv
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir .
COPY alembic.ini ./
COPY migrations ./migrations
COPY data ./data

EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:build_production_app --factory --host 0.0.0.0 --port 8000"]
