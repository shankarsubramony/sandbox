.PHONY: install up down test intake-logs lint

test:
	PYTHONPATH=.:libs:services/intake .venv/bin/pytest -v

install:
	python3 -m venv .venv
	.venv/bin/pip install -e ".[dev]"

up:
	mkdir -p data/intake/incoming data/intake/quarantine data/intake/processed data/intake/failed data/prescriptions
	docker compose up --build -d

down:
	docker compose down

intake-logs:
	docker compose logs -f intake

run-local:
	mkdir -p data/intake/incoming data/intake/quarantine data/intake/processed data/intake/failed data/prescriptions
	PYTHONPATH=.:libs:services/intake DATA_DIR=./data PROVIDER_API_KEYS=dev-provider-key \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8001 --app-dir services/intake --reload
