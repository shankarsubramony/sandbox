.PHONY: install up up-local down down-local test lint run-local run-validation run-patient run-audit run-rules run-eligibility run-prior-auth run-review run-shipping run-coordinator run-mcp run-ui

DOCKER := $(shell command -v docker 2>/dev/null)

PYTEST = .venv/bin/pytest -v
PYTHON = .venv/bin/python

test:
	PYTHONPATH=.:libs:services/intake $(PYTEST) services/intake/tests tests/integration/test_intake_e2e.py
	PYTHONPATH=.:libs:services/validation $(PYTEST) services/validation/tests
	PYTHONPATH=.:libs:services/patient $(PYTEST) services/patient/tests
	PYTHONPATH=.:libs:services/audit $(PYTEST) services/audit/tests
	PYTHONPATH=.:libs:services/rules $(PYTEST) services/rules/tests
	PYTHONPATH=.:libs:services/eligibility $(PYTEST) services/eligibility/tests
	PYTHONPATH=.:libs:services/prior_auth $(PYTEST) services/prior_auth/tests
	PYTHONPATH=.:libs:services/review $(PYTEST) services/review/tests
	PYTHONPATH=.:libs:services/shipping $(PYTEST) services/shipping/tests
	PYTHONPATH=.:libs:services/coordinator $(PYTEST) services/coordinator/tests 2>/dev/null || true
	PYTHONPATH=.:libs:services/pharmacy-mcp $(PYTEST) services/pharmacy-mcp/tests
	PYTHONPATH=.:libs $(PYTEST) tests/integration/test_pipeline_e2e.py

install:
	python3 -m venv .venv
	.venv/bin/pip install -e ".[dev]"

up:
	@if [ -z "$(DOCKER)" ]; then \
		echo "Docker not found. Install Docker Desktop (https://docker.com/products/docker-desktop) or run: make up-local"; \
		exit 1; \
	fi
	mkdir -p data/intake/incoming data/intake/quarantine data/intake/processed data/intake/failed \
		data/prescriptions data/validation data/patients data/audit data/rules data/eligibility \
		data/prior_auth data/review data/shipping data/workflow data/outbox/shipping
	docker compose up --build -d

up-local:
	chmod +x scripts/run-local-stack.sh
	./scripts/run-local-stack.sh

down:
	@if [ -z "$(DOCKER)" ]; then \
		echo "Docker not found. Stop local stack with: make down-local"; \
		exit 1; \
	fi
	docker compose down

down-local:
	chmod +x scripts/stop-local-stack.sh
	./scripts/stop-local-stack.sh

run-local:
	mkdir -p data/intake/incoming data/intake/quarantine data/intake/processed data/intake/failed data/prescriptions data/validation
	PYTHONPATH=.:libs:services/intake DATA_DIR=./data PROVIDER_API_KEYS=dev-provider-key COORDINATOR_URL=http://localhost:8009 \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8001 --app-dir services/intake --reload

run-validation:
	PYTHONPATH=.:libs:services/validation DATA_DIR=./data RULES_DIR=./config/rules PROVIDER_API_KEYS=dev-provider-key \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8003 --app-dir services/validation --reload

run-patient:
	PYTHONPATH=.:libs:services/patient DATA_DIR=./data PROVIDER_API_KEYS=dev-provider-key \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8004 --app-dir services/patient --reload

run-audit:
	PYTHONPATH=.:libs:services/audit DATA_DIR=./data SERVICE_API_KEYS=dev-service-key AUDIT_SIGNING_KEY=dev-audit-signing-key \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8010 --app-dir services/audit --reload

run-rules:
	PYTHONPATH=.:libs:services/rules DATA_DIR=./data CONFIG_RULES_DIR=./config/rules PROVIDER_API_KEYS=dev-provider-key \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8002 --app-dir services/rules --reload

run-eligibility:
	PYTHONPATH=.:libs:services/eligibility DATA_DIR=./data PBM_BASE_URL=http://localhost:8101 PROVIDER_API_KEYS=dev-provider-key \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8005 --app-dir services/eligibility --reload

run-prior-auth:
	PYTHONPATH=.:libs:services/prior_auth DATA_DIR=./data RULES_DIR=./config/rules PA_AUTO_APPROVE_SECONDS=30 PROVIDER_API_KEYS=dev-provider-key \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8006 --app-dir services/prior_auth --reload

run-review:
	PYTHONPATH=.:libs:services/review DATA_DIR=./data JWT_SECRET=dev-jwt-secret COORDINATOR_URL=http://localhost:8009 PROVIDER_API_KEYS=dev-provider-key \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8007 --app-dir services/review --reload

run-shipping:
	PYTHONPATH=.:libs:services/shipping DATA_DIR=./data CRM_BASE_URL=http://localhost:8104 PROVIDER_API_KEYS=dev-provider-key \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8008 --app-dir services/shipping --reload

run-coordinator:
	PYTHONPATH=.:libs:services/coordinator DATA_DIR=./data SERVICES_CONFIG=./config/services.json SERVICE_API_KEYS=dev-service-key PROVIDER_API_KEYS=dev-provider-key \
		.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8009 --app-dir services/coordinator --reload

run-mcp:
	PYTHONPATH=.:libs:services/pharmacy-mcp SERVICES_CONFIG=./config/services.json PROVIDER_API_KEYS=dev-provider-key SERVICE_API_KEYS=dev-service-key \
		.venv/bin/uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8011 --app-dir services/pharmacy-mcp

run-ui:
	cd ui/pharmacist && npm install && npm run dev

intake-logs:
	docker compose logs -f intake

validation-logs:
	docker compose logs -f validation
