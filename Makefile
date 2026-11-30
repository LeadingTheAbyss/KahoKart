.PHONY: install test lint fmt check run

install:
	cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
	npm --prefix frontend install

test:
	cd backend && .venv/bin/python -m pytest -q

lint:
	cd backend && ruff check . && ruff format --check .
	npm --prefix frontend run lint && cd frontend && npx tsc --noEmit

fmt:
	cd backend && ruff check . --fix && ruff format .

check: lint test

run:
	./run.sh
