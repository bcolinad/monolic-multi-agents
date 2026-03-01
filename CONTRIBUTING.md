# Contributing to Research Analyst Agent

Thank you for your interest in contributing! This guide covers everything you need to get started.

## Code of Conduct

This project follows the [Contributor Covenant Code of Conduct](CODE_OF_CONDUCT.md). By participating, you agree to uphold it.

## Getting Started

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) — the **only** supported package manager (never pip, poetry, pipenv, or conda)
- Docker & Docker Compose
- AWS CLI (for LocalStack)

### Setup

```bash
git clone <repo-url>
cd research-analyst-agent

# Start infrastructure (LocalStack, Redis, OpenSearch)
make docker-up

# Install deps, copy .env, run migrations
make setup

# Start dev server
make dev
```

The API will be at `http://localhost:8000` with Swagger docs at `/docs`.

### Environment Variables

Copy `.env.example` to `.env` and fill in values. See `README.md` for key variable descriptions.

```bash
cp .env.example .env
```

## Development Workflow

### 1. Create a Branch

```bash
git checkout -b feat/your-feature main
```

Use conventional prefixes: `feat/`, `fix/`, `refactor/`, `docs/`, `test/`, `chore/`.

### 2. Read the Relevant Skill(s)

**Before writing any code**, read the skill(s) that govern the area you're touching. Skills live in `.agents/skills/` and define the patterns you must follow.

| Area | Skill |
|---|---|
| Agent nodes / prompts | `prompt-engineering-patterns` |
| Agent tools | `python-resilience`, `python-error-handling` |
| API routes / schemas | `async-python-patterns`, `pydantic` |
| Config | `python-configuration`, `pydantic` |
| Tests | `python-testing-patterns` |
| Docker | `docker-expert` |
| CI/CD | `github-actions-templates` |
| General Python | `python-code-style`, `python-clean-code` |

See `.claude/rules/00-skill-enforcement.md` for the full mapping.

### 3. Make Your Changes

Follow these conventions:

- **Async-first** — all I/O functions use `async def`
- **Pydantic v2 only** — `model_validate`, `model_dump` (never v1 methods)
- **structlog only** — no `print()`, no `logging.getLogger()`
- **LangChain modern imports** — `langchain_core`, `langchain_aws`, `langchain_community` (never the legacy `langchain` package)
- **Prompts in `src/agent/prompts/`** — never hardcode prompts in node files

### 4. Write / Update Tests

Every change must have corresponding tests.

```bash
# Run unit tests with coverage gate
make test
```

| Test Level | Directory | Command | Tools |
|---|---|---|---|
| Unit | `tests/unit/` | `make test` | moto, fakeredis, unittest.mock |
| Integration | `tests/integration/` | `make test-integration` | Docker services |
| E2E | `tests/e2e/` | `make test-e2e` | Full stack |
| Regression | `tests/regression/` | `make test-regression` | Never deleted |
| LLM Evals | `tests/evals/` | `make test-evals` | DeepEval |

- **Coverage minimum: 85%** — enforced in CI. If your change drops coverage, add tests before submitting.
- **Regression tests are never deleted.** If you fix a bug, add a regression test in `tests/regression/`.
- Follow patterns in `.agents/skills/python-testing-patterns/`.

### 5. Lint & Type Check

```bash
make format   # Auto-fix formatting
make lint     # ruff check + mypy strict
```

Both must pass clean. CI will reject PRs that fail linting.

### 6. Update Documentation

Update docs based on what you changed:

| What Changed | Update |
|---|---|
| Agent graph (nodes, edges, flow) | `docs/architecture.md` |
| Agent tools (added/removed/renamed) | `docs/architecture.md` |
| Data stores, tables, indexes, Redis keys | `docs/db-schema.dbml` |
| DB schema | Create Alembic migration (`make migrate-create`) + update `docs/db-schema.dbml` |
| API endpoints or request/response shapes | Verify Swagger at `/docs` reflects changes |
| New env vars or config fields | `.env.example` + `README.md` |
| New make commands or setup steps | `README.md` |
| Project folder structure | `README.md` |

### 7. Final Check

Run the full check before committing:

```bash
make check   # format + lint + test
```

## Submitting a Pull Request

### Commit Messages

Use clear, descriptive commit messages:

```
feat: add temporal fact deduplication to store_fact tool
fix: handle empty context in analyze node gracefully
refactor: extract prompt templates to src/agent/prompts/
test: add regression test for malformed JSON analysis output
docs: update architecture diagram with new delivery node
```

### PR Process

1. Push your branch and open a PR against `main`
2. Fill out the [PR template](.github/PULL_REQUEST_TEMPLATE.md) completely
3. Ensure all CI checks pass (lint, unit tests, integration tests)
4. Request review from a maintainer
5. Address feedback and keep the branch up to date with `main`

### PR Checklist

Before marking your PR ready for review:

- [ ] Read the relevant `.agents/skills/` before writing code
- [ ] Tests added/updated — `make test` passes with >= 85% coverage
- [ ] `make lint` passes clean (ruff + mypy)
- [ ] No secrets, tokens, or credentials in committed files
- [ ] Async-first: all I/O functions use `async def`
- [ ] Pydantic v2 API only (`model_validate`, `model_dump`)
- [ ] Logging via `structlog` only (no `print()`, no `logging.getLogger()`)
- [ ] LangChain imports from modern packages
- [ ] DB schema change? Created Alembic migration + updated `docs/db-schema.dbml`
- [ ] Architecture change? Updated `docs/architecture.md`
- [ ] API change? Swagger docs reflect changes
- [ ] README updated if setup steps, env vars, or features changed

## Project Structure

```
src/
  app.py                    # FastAPI application
  config.py                 # Pydantic Settings
  core/
    exceptions.py           # Exception hierarchy
    types.py                # AnalysisResult, domain types
  agent/
    graph.py                # LangGraph StateGraph
    state.py                # Agent state definition
    prompts/                # Prompt templates (system + user)
    nodes/                  # Graph nodes (intake, research, analyze, ...)
    tools/                  # Agent tools (search, query, store, context)
  api/
    routes/                 # FastAPI route handlers
    schemas/                # Request/response Pydantic models
    middleware/             # Error handling middleware
  memory/                   # DynamoDB checkpointer, memory store
  integrations/             # Bedrock, OpenSearch, Redis clients
  observability/            # Logging, tracing, metrics
tests/
  unit/                     # Unit tests with moto/fakeredis
  integration/              # Docker service tests
  e2e/                      # Full stack tests
  regression/               # Bug fix regression tests (never deleted)
  evals/                    # DeepEval LLM evaluations
docs/
  architecture.md           # Eraser.io diagram-as-code
  db-schema.dbml            # dbdiagram.io schema
```

## Reporting Issues

- **Bugs:** Use the [Bug Report](https://github.com/your-org/research-analyst-agent/issues/new?template=bug_report.yml) template
- **Features:** Use the [Feature Request](https://github.com/your-org/research-analyst-agent/issues/new?template=feature_request.yml) template
- **Docs:** Use the [Documentation](https://github.com/your-org/research-analyst-agent/issues/new?template=documentation.yml) template
- **Security:** See [SECURITY.md](SECURITY.md) — do **not** open a public issue

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
