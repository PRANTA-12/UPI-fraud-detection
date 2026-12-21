# syntax=docker/dockerfile:1
FROM python:3.12-slim

# EXTRAS=ml additionally installs training/explainability deps (used by the `trainer` compose service).
ARG EXTRAS=""

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

WORKDIR /app

COPY requirements.txt requirements-ml.txt ./
RUN pip install --retries 10 --timeout 120 -r requirements.txt \
 && if [ "$EXTRAS" = "ml" ]; then pip install --retries 10 --timeout 120 -r requirements-ml.txt; fi

RUN useradd --create-home --uid 10001 sentinel

COPY --chown=sentinel:sentinel api ./api
COPY --chown=sentinel:sentinel core ./core
COPY --chown=sentinel:sentinel streaming ./streaming
COPY --chown=sentinel:sentinel ml ./ml
COPY --chown=sentinel:sentinel static ./static
COPY --chown=sentinel:sentinel models ./models
COPY --chown=sentinel:sentinel scripts ./scripts
COPY --chown=sentinel:sentinel migrations ./migrations
COPY --chown=sentinel:sentinel alembic.ini load_data.py ./

USER sentinel
EXPOSE 8000

# PORT defaults to 8000 (platforms such as Render inject their own).
CMD ["sh", "-c", "python -m alembic upgrade head && exec uvicorn api.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"]
