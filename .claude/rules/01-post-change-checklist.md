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

## Scope — When to Run the Full Checklist

The full checklist (security review, tests, lint) applies ONLY when **source code or test code is modified** — i.e., changes under `src/**/*.py`, `tests/**/*.py`, `docker/**`, `alembic/**`, or any file that affects runtime behavior.

**SKIP steps 1–3** (security review, tests, lint) when the task is LIMITED to:
- **Documentation-only changes** — editing `README.md`, `docs/**/*.md`, `docs/**/*.dbml`, comments, or docstrings in isolation.
- **Dependency-only changes** — adding/removing packages in `pyproject.toml` and running `uv sync`. Only follow step 4 (Dependency Changes) in this case.
- **Configuration/metadata-only changes** — editing `.claude/`, `.github/`, `Makefile`, or CI config that does not affect Python source.

If a task combines documentation AND code changes, run the full checklist for the code portion.

## 1. Security Review (CODE CHANGES ONLY — before tests)

Before running tests, review your changes against the `.agents/skills/owasp-top-10/` skill for security vulnerabilities. Check for the OWASP Top 10 risks relevant to the code you touched:

| Files Changed | Check For |
|---|---|
| `src/api/**` (endpoints, routes) | **A01** Broken Access Control, **A03** Injection, **A10** SSRF |
| `src/config.py`, `.env*`, secrets | **A02** Cryptographic Failures, **A05** Security Misconfiguration |
| User input handling, prompts, queries | **A03** Injection (SQL, command, prompt injection) |
| `src/agent/**` (graph, nodes, tools) | **A04** Insecure Design, **A03** Injection |
| Auth, sessions, tokens | **A07** Authentication Failures |
| `pyproject.toml`, dependencies | **A06** Vulnerable and Outdated Components |
| `src/integrations/**` (external calls) | **A10** SSRF, **A08** Integrity Failures |
| Logging, error handling | **A09** Logging & Monitoring Failures (no secrets in logs) |

**How to review:**
1. Identify which OWASP categories apply to your changes (use table above)
2. Read the relevant reference file(s) from `.agents/skills/owasp-top-10/references/`
3. Verify your code follows the **secure patterns** and avoids the **vulnerable patterns**
4. Fix any issues found BEFORE proceeding to tests

## 2. Tests (CODE CHANGES ONLY)

```bash
make test
```

- Write or update tests for every changed/added function
- Follow patterns in `.agents/skills/python-testing-patterns/`
- Coverage MUST stay >= 85% — if it drops, add tests before proceeding
- If tests fail, fix the code immediately — do not move on

## 3. Lint & Type Check (CODE CHANGES ONLY)

```bash
make lint
```

- `ruff check` and `mypy` must both pass clean
- Run `make format` first if there are formatting issues

## 4. Dependency Changes (CONDITIONAL)

When adding or removing a Python dependency:

1. **Always use `uv`** — NEVER `pip install`, `pip uninstall`, or manual edits to `uv.lock`
2. Add/remove the dependency in `pyproject.toml` (under `dependencies` or `[project.optional-dependencies]`)
3. Run `uv sync` (or `uv sync --extra <group>`) to update `uv.lock` and install
4. Verify the lock file updated: `git diff uv.lock` should show changes
5. Run `make test` to confirm nothing broke

```bash
# Add a dependency
# 1. Edit pyproject.toml to add the package
# 2. Then sync:
uv sync              # for core deps
uv sync --extra dev  # for dev deps
```

## 5. Documentation Updates (MANDATORY when applicable)

**This step is NOT optional.** After any code modification that affects API, agents, state, schemas, or env vars, the corresponding documentation MUST be updated in the same task. See `.claude/rules/02-documentation-sync.md` for the full enforcement rule.

Use the tables below to determine what to update based on what changed.

### README.md

| What Changed | Section to Update in `README.md` |
|---|---|
| New env vars or config fields | **Environment Variables** section + update `.env.example` |
| New make commands or setup steps | **Quick Start** / **Development** sections |
| New dependencies (major additions) | **Tech Stack** section |
| Project folder structure changes | **Project Structure** section |
| New scripts or tools | **Usage** / **Scripts** section |
| Prompt templates (new files created) | **Project Structure** section |

### docs/*.md

| What Changed | File to Update |
|---|---|
| Agent graph nodes, edges, or flow | `docs/architecture.md` — eraser.io diagram and Data Flow section |
| Agent tools (added/removed/renamed) | `docs/architecture.md` — tool shapes and connections |
| Memory distribution changes | `docs/architecture.md` — Memory Distribution table |
| Data stores, tables, indexes, or Redis keys | `docs/db-schema.dbml` — DBML schema |
| DB schema (DynamoDB, OpenSearch mappings) | `docs/db-schema.dbml` + run `make migrate-create` for Alembic migration |

### postman/

| What Changed | File to Update |
|---|---|
| API endpoints (added/removed/renamed) | `postman/research-analyst-agent.postman_collection.json` — add/remove/rename requests |
| Request/response schemas (fields, types, validation) | `postman/research-analyst-agent.postman_collection.json` — update request body, headers, and example responses |
| URL paths, query params, or path params | `postman/research-analyst-agent.postman_collection.json` — update request URLs and params |
| Auth mechanism changes | `postman/research-analyst-agent.postman_collection.json` — update auth config in collection or requests |
| New env vars needed for API calls | `postman/research-analyst-agent.postman_environment.json` — add new variables |
| Base URL or port changes | `postman/research-analyst-agent.postman_environment.json` — update `base_url` variable |

### .env.example and .env

**ALWAYS keep `.env.example` in sync with actual environment variables used by the application.** When any code change introduces, renames, or removes an environment variable:

| What Changed | Action |
|---|---|
| New env var read in code (`os.getenv`, `config.py`, Pydantic `Settings`) | Add it to `.env.example` with a sensible default or placeholder, grouped under the correct section |
| Env var renamed | Update the name in `.env.example` (and remind the user to update their `.env`) |
| Env var removed from code | Remove it from `.env.example` |
| Default value changed in code | Update the default in `.env.example` to match |

**Important:** After updating `.env.example`, remind the user to sync their local `.env` file with any new or renamed variables.

### Auto-generated docs

| What Changed | Verification |
|---|---|
| API endpoints, request/response shapes | Verify Swagger docs at `/docs` reflect changes (auto-generated from FastAPI + Pydantic schemas) |

## 6. Verification Summary

After completing the checklist, briefly confirm the steps that were applicable:
- **Code changes:** Security review (pass/fail + OWASP categories), tests (pass/fail + coverage %), lint (pass/fail)
- **Docs-only / deps-only changes:** Confirm which files were updated — no test/lint/security output needed
- Docs updated: which files (if any)

## Quick Reference

```bash
make format     # Auto-fix formatting
make lint       # Ruff + MyPy
make test       # Unit tests with >= 85% coverage
make check      # All three in sequence
```
