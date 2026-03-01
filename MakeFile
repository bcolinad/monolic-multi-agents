.PHONY: setup dev test test-unit test-integration test-e2e test-regression test-evals test-all lint format check migrate migration docker-up docker-down docker-reset docker-dev docker-dev-down docker-prod docker-prod-down clean

# ── Setup ─────────────────────────────────────────────
setup: docker-up
	uv sync --extra dev
	cp -n .env.example .env || true
	uv run alembic upgrade head
	@echo "Setup complete. Run 'make dev' to start."

# ── Docker (infrastructure only) ─────────────────────
docker-up:
	docker compose -f docker/docker-compose.yml down -v && docker compose -f docker/docker-compose.yml up --build

docker-down:
	docker compose -f docker/docker-compose.yml down -v

docker-reset:
	docker compose -f docker/docker-compose.yml down -v
	docker compose -f docker/docker-compose.yml up -d
# ── Docker (full stack with app) ─────────────────────
docker-dev:
	docker compose -f docker/docker-compose.yml --profile dev up --build

docker-dev-down:
	docker compose -f docker/docker-compose.yml --profile dev down

docker-prod:
	docker compose -f docker/docker-compose.yml --profile prod up --build -d

docker-prod-down:
	docker compose -f docker/docker-compose.yml --profile prod down

# ── Development (local, no Docker app) ───────────────
dev: clean
	uv run python run.py

# ── Database ──────────────────────────────────────────
migrate:
	uv run alembic upgrade head

migrate-create:
	@read -p "Migration message: " msg; \
	uv run alembic revision --autogenerate -m "$$msg"

# ── Quality ───────────────────────────────────────────
test:
	uv run pytest tests/unit/ -v --cov=src --cov-report=term-missing --cov-fail-under=85

test-unit:
	uv run pytest tests/unit/ -v

test-integration:
	uv run pytest tests/integration/ -v -m integration

test-e2e:
	uv run pytest tests/e2e/ -v -m e2e

test-regression:
	uv run pytest tests/regression/ -v -m regression

test-evals:
	uv run pytest tests/evals/ -v -m evals

test-all: test test-integration test-e2e test-regression test-evals

check: format lint test
	@echo "All checks passed."

lint:
	uv run ruff check src/ tests/
	uv run mypy src/

format:
	uv run ruff check src/ tests/ --fix
	uv run ruff format src/ tests/

# ── Cleanup ───────────────────────────────────────────
clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .ruff_cache -exec rm -rf {} + 2>/dev/null || true
	rm -rf .files/
	rm -rf htmlcov/ .coverage
