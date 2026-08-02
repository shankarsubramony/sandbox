.PHONY: install up down test intake-logs validation-logs lint run-local run-validation

test:
	PYTHONPATH=.:libs:services/intake .venv/bin/pytest -v services/intake/tests tests
	PYTHONPATH=.:libs:services/validation .venv/bin/pytest -v services/validation/tests

install:
	python3 -m venv .venv
	.venv/bin/pip install -e ".[dev]"

up:
	mkdir -p data/intake/incoming data/intake/quarantine data/intake/processed data/intake/failed data/prescriptions data/validation
	docker compose up --build -d

down:
	docker compose down

intake-logs:
	docker compose logs -f intake

run-local:
	mkdir -p data/intake/incoming data/intake/quarantine data/intake/processed data/intake/failed data/prescriptions data/validation
	PYTHONPATH=.:libs:services/intake DATA_DIR=./data PROVIDER_API_KEYS=dev-provider-key \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8001 --app-dir services/intake --reload

run-validation:
	mkdir -p data/prescriptions data/validation
	PYTHONPATH=.:libs:services/validation DATA_DIR=./data RULES_DIR=./config/rules PROVIDER_API_KEYS=dev-provider-key \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8003 --app-dir services/validation --reload

validation-logs:
	docker compose logs -f validation
