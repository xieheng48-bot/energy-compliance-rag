.PHONY: install backend-dev frontend-dev test eval ingest compose-up compose-down build-frontend

install:
	pip install -r backend/requirements.txt
	cd frontend && npm install

backend-dev:
	PYTHONPATH=. uvicorn backend.app.main:app --host 0.0.0.0 --port 8000 --reload

frontend-dev:
	cd frontend && npm run dev

test:
	PYTHONPATH=. pytest backend/tests -q

eval:
	PYTHONPATH=. python scripts/evaluate.py

ingest:
	PYTHONPATH=. python scripts/ingest.py

build-frontend:
	cd frontend && npm run build

compose-up:
	docker compose -f deploy/docker-compose.yml up -d --build

compose-down:
	docker compose -f deploy/docker-compose.yml down
