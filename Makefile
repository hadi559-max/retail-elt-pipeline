# Laptop run without Docker: needs Python 3.11+ and a Postgres you can reach (see .env.example).
PY ?= python
export PYTHONPATH := src
export STORAGE_BACKEND ?= local
export LOCAL_STORE_ROOT ?= data/lake
export ORDERS_FILE ?= data/generated/store_api/orders.jsonl.gz
export DBT_PROFILES_DIR ?= dbt

.PHONY: install generate api run dbt test lint up down demo

install:
	$(PY) -m pip install -e ".[dev]"

generate:
	$(PY) -m pipeline generate --data-dir data/generated

api:
	uvicorn pipeline.mock_api.app:app --port 8000

# Two daily runs, a month apart, to show incremental loading.
run:
	$(PY) -m pipeline all --data-dir data/generated --as-of 2026-10-31T23:59:59Z --up-to-month 2026-10
	$(PY) -m pipeline all --data-dir data/generated --as-of 2026-11-30T23:59:59Z

dbt:
	cd dbt && dbt build  # runs the price snapshot in order, after staging

test:
	$(PY) -m pytest -q

lint:
	ruff check src tests airflow

up:
	docker compose up --build -d

down:
	docker compose down -v
