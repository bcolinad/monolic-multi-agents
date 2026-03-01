---
description: Mandatory checklist after EVERY code modification. Enforces testing, coverage, linting, and documentation updates.
globs:
  - "src/**/*.py"
  - "tests/**/*.py"
  - "docker/**/*"
  - "alembic/**/*"
  - "docs/**/*"
---

# Post-Change Checklist

After EVERY code modification in this repository, you MUST complete ALL applicable steps below. Do NOT skip any step. Do NOT consider the task done until every step passes.

## 1. Tests (ALWAYS)

```bash
make test
```

- Write or update tests for every changed/added function
- Follow patterns in `.agents/skills/python-testing-patterns/`
- Coverage MUST stay >= 85% — if it drops, add tests before proceeding
- If tests fail, fix the code immediately — do not move on

## 2. Lint & Type Check (ALWAYS)

```bash
make lint
```

- `ruff check` and `mypy` must both pass clean
- Run `make format` first if there are formatting issues

## 3. Documentation Updates (CONDITIONAL)

Update docs based on WHAT was changed:

| What Changed | Update |
|---|---|
| Agent graph nodes, edges, or flow | `docs/architecture.md` — update the eraser.io diagram and Data Flow section |
| Agent tools (added/removed/renamed) | `docs/architecture.md` — update tool shapes and connections |
| Data stores, tables, indexes, or Redis keys | `docs/db-schema.dbml` — update the DBML schema |
| DB schema (DynamoDB, OpenSearch mappings) | Also run `make migrate-create` for Alembic migration |
| API endpoints, request/response shapes | Verify Swagger docs at `/docs` reflect changes (FastAPI auto-generates from Pydantic schemas) |
| New env vars or config fields | Update `.env.example` and `README.md` (Environment Variables section) |
| New make commands or setup steps | Update `README.md` (Quick Start / Development sections) |
| New dependencies | Verify `uv.lock` is updated, update README Tech Stack if it's a major addition |
| Project folder structure changes | Update `README.md` (Project Structure section) |
| Memory distribution changes | Update `docs/architecture.md` (Memory Distribution table) |
| Prompt templates (added/modified) | Update `README.md` (Project Structure) if new files were created |

## 4. Verification Summary

After completing the checklist, briefly confirm:
- Test results: pass/fail + coverage %
- Lint results: pass/fail
- Docs updated: which files (if any)

## Quick Reference

```bash
make format     # Auto-fix formatting
make lint       # Ruff + MyPy
make test       # Unit tests with >= 85% coverage
make check      # All three in sequence
```
