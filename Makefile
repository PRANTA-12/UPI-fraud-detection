.PHONY: help setup up down logs migrate load train legacy test lint clean
help:      ; @grep -E '^[a-z-]+:.*;' Makefile | sed 's/:.*; *#/  #/' | sed 's/:.*;//'
setup:     ; python scripts/generate_env.py                              # create .env with random secrets
up:        ; docker compose up -d --build                                # db, redis, migrate, api, consumer, producer
down:      ; docker compose down
logs:      ; docker compose logs -f api consumer producer
migrate:   ; docker compose run --rm migrate                             # alembic upgrade head
load:      ; docker compose --profile tools run --rm loader              # needs creditcard.csv in this folder
train:     ; docker compose --profile tools run --rm trainer             # writes a new version into ./models
legacy:    ; python -m ml.import_legacy --model fraud_model.pkl --features features.pkl
test:      ; python -m pytest
lint:      ; ruff check .
clean:     ; find . -name __pycache__ -type d -prune -exec rm -rf {} + ; rm -rf .pytest_cache .ruff_cache .coverage htmlcov
