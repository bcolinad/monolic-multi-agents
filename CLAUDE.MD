# CLAUDE.md — Research & Analysis Agent

## Project

Multi-agent research and delivery system built with LangChain + LangGraph on AWS Bedrock (Claude Sonnet 4). An intelligent **Supervisor** agent uses LLM-powered intent classification to orchestrate two sub-agents: **Brain** (research and analysis) and **Voice** (Slack/Email delivery). Researches topics, retrieves knowledge, tracks the evolution of facts over time, produces structured analysis, and delivers results via `slack_sdk` and `aiosmtplib`.

## Tech Stack

### Core
- **Language:** Python 3.12+
- **Package Manager:** uv (NEVER pip, poetry, pipenv, conda)
- **Web Framework:** FastAPI (async)
- **LLM Abstraction Layer:** LangChain (`langchain_core`, `langchain_aws`, `langchain_community`)
- **Agent Orchestration:** LangGraph (StateGraph) — Supervisor → Brain + Voice
- **Foundation Model:** AWS Bedrock — Claude Sonnet 4 (`us.anthropic.claude-sonnet-4-20250514-v1:0`)
- **Embeddings:** Amazon Titan Embed v2 (`amazon.titan-embed-text-v2:0`) via LangChain `BedrockEmbeddings`

### Memory & Data
- **Session Memory (Checkpoints):** DynamoDB — LangGraph Checkpointer
- **Cross-Session Memory:** DynamoDB — LangGraph Store + LangMem
- **Semantic Memory (Vector RAG):** OpenSearch Serverless — k-NN via LangChain `OpenSearchVectorSearch`
- **Temporal Memory (Facts + Cache):** Redis — sorted sets, Streams, TTL cache
- **Database Migrations:** Alembic

### Observability & Evaluation
- **LLM Tracing:** LangSmith (agent runs, tool calls, token usage, latency)
- **LLM Output Evaluation:** DeepEval (relevancy, hallucination, faithfulness, task completion)
- **Infrastructure Monitoring:** AWS CloudWatch (metrics, logs, alarms)
- **Logging:** structlog (structured JSON)

### Documentation & Diagrams
- **Architecture & UML Diagrams:** Eraser.io (diagram-as-code in `docs/architecture.md`)
- **Database Visualization:** dbdiagram.io (DBML syntax in `docs/db-schema.dbml`)
- **API Documentation:** Swagger / OpenAPI (auto-generated from FastAPI + Pydantic schemas)
- **Project Documentation:** README.md

### Testing
- **Unit Testing:** pytest + moto (AWS mocking) + fakeredis + unittest.mock
- **Integration Testing:** pytest + LocalStack + Docker services
- **End-to-End Testing:** pytest + httpx.AsyncClient
- **Regression Testing:** pytest (dedicated `tests/regression/`, never deleted)
- **LLM Evaluation Testing:** DeepEval + Confident AI dashboard
- **Coverage:** pytest-cov (minimum 85%)

### Code Quality
- **Linting:** ruff
- **Type Checking:** mypy (strict mode)
- **Formatting:** ruff format
- **Schemas & Validation:** Pydantic v2

### Infrastructure & CI/CD
- **Containerization:** Docker + Docker Compose
- **Local AWS Emulation:** LocalStack
- **IaC:** AWS CDK (Python)
- **CI/CD:** GitHub Actions
- **Delivery Integrations:** Slack (`slack_sdk` AsyncWebClient) + Email (`aiosmtplib`)

## LangChain + LangGraph Relationship

LangChain and LangGraph work TOGETHER — they are complementary, not alternatives:

- **LangChain** = the abstraction layer: `ChatBedrock`, `BedrockEmbeddings`, `OpenSearchVectorSearch`, `@tool` decorator, prompt templates, callbacks, output parsers.
- **LangGraph** = the orchestration layer: `StateGraph`, nodes, conditional edges, checkpointers, memory stores, `Command(goto=...)`.

Use LangChain components INSIDE LangGraph nodes. Always import from modern packages:
- `langchain_core` — base classes, prompts, tools, messages, runnables
- `langchain_aws` — `ChatBedrock`, `BedrockEmbeddings`
- `langchain_community` — `OpenSearchVectorSearch`, community integrations
- NEVER import from legacy `langchain` package directly

## Agent Tools

| Tool | Backend | Description |
|---|---|---|
| `search_knowledge_base` | OpenSearch via LangChain | Semantic search over embedded documents. Returns top-k relevant chunks. |
| `query_temporal_facts` | Redis sorted sets | ZRANGEBYSCORE for time-range queries. Returns fact evolution chain for an entity. |
| `store_fact` | Redis + Streams | Stores fact with bi-temporal metadata (valid_from/to, recorded_at, supersedes). Audit via Streams. |
| `get_user_context` | dict / Redis | Retrieves user preferences and past query summaries for personalization. |
| `classify_intent` | LLM (Supervisor) | Classifies query into `research_only`, `delivery_only`, `research_and_delivery`, or `clarification_needed`; extracts email/Slack channel. |
| `slack_send_message` | Slack API (`slack_sdk`) | Sends formatted Slack messages via `AsyncWebClient.chat_postMessage()`. |
| `email_send` | SMTP (`aiosmtplib`) | Sends formatted HTML email via `aiosmtplib.send()` with TLS. |

**Output:** `SupervisorResponse` (wraps `AnalysisResult` + delivery status + routing metadata) or direct `AnalysisResult` for Brain-only calls.

**Supervisor prompts:** `src/agents/supervisor/prompts/` (classify_intent)
**Voice prompts:** `src/agents/voice/prompts/` (format_message)

## Golden Rule

**`.agents/skills/` is the single source of truth for ALL coding standards and patterns.** Before writing or modifying ANY code, read the relevant skill(s) and follow them exactly. See `.claude/rules/00-skill-enforcement.md` for the full mapping.

## Quick Commands

```bash
make dev              # Local infra + API server
make test             # Unit tests with moto (≥85% coverage)
make test-all         # Unit + integration + e2e + regression + evals
make check            # Format + lint + test — before every commit
make migrate          # Run Alembic migrations
make migrate-create   # Create new Alembic migration
```

## After EVERY Code Change

1. Read the relevant skill(s) for the area touched
2. Write/update tests per `.agents/skills/python-testing-patterns/`
3. `make test` — must pass ≥85% coverage
4. Fix failures immediately
5. **MANDATORY — Sync documentation** (see `.claude/rules/02-documentation-sync.md` for the full mapping):
   - If API endpoints, schemas, or request/response fields changed → update `postman/` collection (request bodies + test scripts)
   - If agent graphs, nodes, state, tools, or routing changed → update `docs/architecture.md` (diagram + text)
   - If DB schema changed → update `docs/db-schema.dbml` + create Alembic migration
   - If architecture, features, or response shape changed → update `README.md`
   - If env vars added/renamed/removed → update `.env.example` and remind user to sync `.env`
6. `make lint` — must pass clean
7. **Do NOT consider the task complete until all applicable docs are in sync with the code**