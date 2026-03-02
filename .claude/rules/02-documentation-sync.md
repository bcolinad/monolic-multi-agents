---
description: Mandatory documentation sync rule. Any code change that affects API, agents, state, or schemas MUST update docs/, postman/, and README.md.
globs:
  - "src/**/*.py"
  - "tests/**/*.py"
---

# Documentation Sync Rule

**This is a MANDATORY rule, not optional.** Whenever a code change affects any of the areas listed below, the corresponding documentation files MUST be updated in the SAME commit (or task). Do NOT consider the task complete until all applicable documentation is in sync.

## When to Trigger

Any code change that touches:
- API endpoints, routes, or middleware (`src/api/**`)
- Request/response schemas or Pydantic models (`src/api/schemas/**`)
- Agent graphs, nodes, edges, or state definitions (`src/agents/**`)
- Agent tools (added, removed, renamed, or changed signatures)
- LLM integration or config (`src/integrations/llm.py`, `src/config.py`)
- Environment variables (new, renamed, or removed)

## What to Update

### 1. `postman/` — API Collection and Environment

| What Changed | Required Update |
|---|---|
| API endpoints added/removed/renamed | Add/remove/rename requests in `postman/research-analyst-agent.postman_collection.json` |
| Request body fields added/removed/renamed | Update the `raw` body JSON in the corresponding request |
| Response fields added/removed/renamed | Update or add test scripts (`event[listen=test]`) validating the new fields |
| URL paths, query params, or path params changed | Update request URLs and params |
| Auth mechanism changed | Update auth config in collection or individual requests |
| New env vars needed for API calls | Add variables to `postman/research-analyst-agent.postman_environment.json` |

### 2. `docs/architecture.md` — Architecture Diagram and Documentation

| What Changed | Required Update |
|---|---|
| Agent graph nodes, edges, or flow | Update the eraser.io diagram-as-code block AND the text description |
| Agent state fields (new/removed/renamed) | Update the relevant state description section |
| Agent responsibilities changed | Update the agent responsibility description |
| Agent tools added/removed/renamed | Update tool shapes and connections in the diagram |
| LLM config or routing logic changed | Update Data Flow section and Conversation Context Flow table |
| Memory/data store changes | Update Memory Distribution table |
| New API endpoints | Update API Entry Points table |

### 3. `docs/db-schema.dbml` — Database Schema

| What Changed | Required Update |
|---|---|
| DynamoDB tables/indexes/fields changed | Update DBML table definitions |
| Redis data structures changed | Update Redis comments section |
| OpenSearch index mappings changed | Update OpenSearch comments section |
| New relationships between tables | Update Ref declarations |

### 4. `README.md` — Project Documentation

| What Changed | Required Update |
|---|---|
| Agent architecture or flow changed | Update **Architecture** section (diagram + agent descriptions) |
| API request/response fields changed | Update **Response** JSON example and **Usage** curl examples |
| New env vars or config | Update **Configuration** table + `.env.example` |
| Project structure changed | Update **Project Structure** tree |
| New features or capabilities | Update **Features** list and **About** section |
| New API endpoints | Update **API Endpoints** table |

### 5. `.env.example` — Environment Variables

| What Changed | Required Update |
|---|---|
| New env var used in code | Add to `.env.example` with default/placeholder; remind user to sync `.env` |
| Env var renamed | Rename in `.env.example`; remind user to sync `.env` |
| Env var removed | Remove from `.env.example` |

## Enforcement

- Before marking any task as complete, verify ALL applicable documentation files are updated
- If you are unsure whether a doc update is needed, **update it** — it is better to have up-to-date docs than to skip
- Documentation updates do NOT require running tests or lint (see `01-post-change-checklist.md` scope rules)
- When reviewing your own changes, ask: "If someone reads only the docs and Postman collection, would they understand the current API and architecture?" — if not, the docs are out of sync
