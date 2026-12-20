.PHONY: setup backend frontend test lint eval-dry docker-up docker-down

setup:
	python -m venv backend/.venv
	backend/.venv/bin/pip install -r backend/requirements.txt
	npm --prefix frontend install

backend:
	cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

frontend:
	npm --prefix frontend run dev

test:
	backend/.venv/bin/pytest backend/tests --cov=backend/app/services --cov=backend/app/db
	npm --prefix frontend test

lint:
	backend/.venv/bin/ruff check backend/app backend/tests
	backend/.venv/bin/mypy --config-file backend/pyproject.toml --explicit-package-bases backend/app
	npm --prefix frontend run lint
	npm --prefix frontend run typecheck

eval-dry:
	backend/.venv/bin/python eval/run_eval.py --dry

docker-up:
	docker compose up --build

docker-down:
	docker compose down
