# Research Analyst Agent

An autonomous AI research agent that investigates topics, retrieves knowledge from multiple data stores, tracks how facts evolve over time, and delivers structured analysis — orchestrated by a multi-agent system built with LangChain + LangGraph on AWS Bedrock.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB.svg)](https://www.python.org/downloads/)
[![Build](https://img.shields.io/github/actions/workflow/status/bcolinad/research-analyst-agent/test.yml?branch=main&label=tests)](https://github.com/bcolinad/research-analyst-agent/actions)
[![Coverage](https://img.shields.io/badge/coverage-%E2%89%A585%25-brightgreen.svg)]()

## About

Most research tasks require pulling information from scattered sources, comparing what changed over time, and synthesizing it into something actionable. This system uses a **multi-agent architecture** with three specialized LangGraph agents:

- **Supervisor** — intelligent orchestrator with LLM-powered intent classification that routes between agents, extracts delivery details (email addresses, Slack channels) from queries, returns clarification responses when delivery info is missing, tracks which agents were invoked (`routed_agents`) and explains why (`routing_decision`), and aggregates results with full audit trail
- **Brain** ("The Brain") — autonomous research agent that plans strategies, retrieves documents and temporal facts, synthesizes analysis with confidence scoring; receives full LLM config (`llm_client_type`, `llm_client_model_id`, `llm_client_model_fallback_id`)
- **Voice** — delivery agent that formats analysis into Slack and Email messages using the same configurable LLM (with automatic fallback) and delivers via `slack_sdk` and `aiosmtplib`

Built with **LangChain** (abstraction layer) and **LangGraph** (orchestration) on top of **AWS Bedrock** (Claude Sonnet 4), the system uses a multi-store memory architecture — DynamoDB for session state, OpenSearch for semantic search, and Redis for temporal fact tracking.

## Features

- **Multi-agent orchestration** — Supervisor routes between Brain (research) and Voice (delivery) agents with per-agent execution logging and audit trail
- **Autonomous research loop** — Brain agent plans search queries, retrieves context, and iterates up to 3 times until confident
- **Temporal fact tracking** — stores facts with bi-temporal metadata (valid_from/to, recorded_at) and tracks how entities change over time
- **Multi-store retrieval** — semantic search (OpenSearch k-NN), time-range queries (Redis sorted sets), and user context in a single step
- **RAG source attribution** — every retrieved document carries metadata (title, source, relevance score) through the entire pipeline; the LLM is instructed to cite sources, and a fallback mechanism guarantees sources are always present in the response
- **Map-reduce for large context** — when retrieved documents exceed a threshold (default 5), a map phase summarizes each chunk before a reduce phase synthesizes the final analysis, avoiding token limit issues
- **Structured output** — every run produces a typed `AnalysisResult` with summary, key findings, temporal changes, confidence score, and sources
- **Confidence-aware** — the agent assesses its own confidence and can loop back for more research when information is insufficient
- **Multi-provider LLM support** — supports AWS Bedrock (Claude Sonnet 4) and Google Vertex AI (Gemini 2.0 Flash) with automatic fallback to a secondary model
- **Real Slack/Email delivery** — Voice agent sends messages via `slack_sdk` (`AsyncWebClient`) and emails via `aiosmtplib` (async SMTP with TLS); config-gated with fail-open design
- **Intelligent routing** — Supervisor classifies user intent (research_only, delivery_only, research_and_delivery, clarification_needed) via LLM and extracts email addresses and Slack channels from the query
- **Conversation-aware delivery** — Voice agent receives the original user query, email, and target Slack channel for personalized message formatting
- **JWT + API key dual authentication** — JWT Bearer token auth with refresh tokens, plus legacy API key fallback; admin user seeded on startup
- **Cost monitoring** — per-conversation token usage tracking in DynamoDB with atomic counters, configurable pricing per model
- **Prompt caching** — Anthropic prompt caching on Bedrock for repeated system prompts, reducing input token costs
- **Content safety** — AWS Bedrock Guardrails (content filters, PII detection/anonymization, denied topics, prompt attack detection) and Vertex AI Safety Filters (harm category blocking)
- **Cloud prompt management** — cloud-first prompt retrieval (Bedrock Agent / Vertex AI) with Redis cache (1h TTL) and local fallback
- **API security** — dual authentication, per-endpoint rate limiting, security headers, model ID allowlist, and prompt injection defense (OWASP Top 10)
- **Full observability** — LangSmith tracing, DeepEval LLM evaluation (with Confident AI dashboard), CloudWatch metrics, OpenTelemetry + Jaeger distributed tracing, and structured JSON logging with token usage and latency tracking
- **Self-improvement pipeline** — closed-loop system that evaluates agent runs (DeepEval), detects quality trends, generates LLM-driven prompt improvement proposals, validates through safety services, and requires human approval before deployment
- **Postman collection** — ready-to-import Postman collection with auto-token management for all API endpoints

## Architecture

```
Client -> [JWT/API Key Auth + Rate Limit + Security Headers] -> FastAPI
                                                                  |
                                                          Supervisor Agent
                                                     (LLM intent classification)
                                                         /               \
                                                   Brain Agent        Voice Agent
                                                   (research)        (delivery)
                                                        |                 |
                                    intake -> research -> retrieve -> analyze -> format_output
                                                  |              |
                                         [Prompt Manager]  [Bedrock Guardrails]
                                         [search_knowledge_base]  [Vertex AI Safety]
                                         [query_temporal_facts]   [Cost Tracker -> DynamoDB]
                                         [get_user_context]       [store_fact]
                                                                      |
                                    prepare_delivery -> deliver_slack -> deliver_email -> confirm_delivery
                                         |                   |                 |
                                    [Deterministic    [slack_sdk]       [aiosmtplib]
                                     Formatters]      [Block Kit]       [SMTP Server]
```

### Supervisor Agent

**Responsibility:** Classify user intent via LLM, extract delivery details from the query, route between Brain and Voice agents. Returns clarification responses when delivery info is missing. Track which agents were invoked and why. Aggregate results and audit logs.

LLM-powered intent classification routing:

1. **classify_intent** — uses `invoke_llm_with_fallback` to classify intent (`research_only`, `delivery_only`, `research_and_delivery`, `clarification_needed`) and extract email/channel from the query
2. **route_after_classify** — routes to `invoke_brain` for research, `invoke_voice` for delivery-only, or `finalize` for clarification
3. **invoke_brain** — delegates to the Brain agent, collects `brain_result` and `agent_logs`; records routing decision
4. **route_after_brain** — routes to `invoke_voice` if `intent=research_and_delivery` and Brain succeeded, otherwise to finalize
5. **invoke_voice** — delegates to the Voice agent, passes `extracted_email`, `extracted_slack_channel`, full LLM config, and `query`
6. **finalize** — combines results into `SupervisorResponse` with `status`, `intent`, `clarification_needed`, `routed_agents`, and `routing_decision`

The response includes `status` (`completed`, `clarification_needed`, `failed`), `intent`, `routed_agents`, and `routing_decision` explaining why.

### Brain Agent ("The Brain")

**Responsibility:** Research and analysis engine. Takes a user query and LLM config, plans research strategies, retrieves documents and temporal facts, and produces a structured `AnalysisResult` with confidence scoring.

1. **intake** — validates and extracts the research topic
2. **research** — the configured LLM plans search queries, entities, and time ranges (supports Bedrock and Vertex AI with automatic fallback)
3. **retrieve_context** — calls 3 tools in parallel: OpenSearch k-NN, Redis sorted sets, user context cache
4. **analyze** — synthesizes all context into a structured JSON analysis with source attribution; uses map-reduce when documents exceed threshold
5. **format_output** — validates into a typed Pydantic `AnalysisResult`

The analyze node can loop back to research (max iterations configurable per request, capped at 5) if it determines more information is needed.

### Voice Agent

**Responsibility:** Delivery agent. Takes an analysis result, formats it into Slack Block Kit messages and professional HTML emails using deterministic formatters (no LLM call), and delivers via MCP. Fail-open design ensures delivery errors never block the response.

1. **prepare_delivery** — uses deterministic formatters to produce Slack Block Kit blocks (headers, sections, dividers, context blocks with confidence) and professional HTML emails with inline CSS (branded header, styled tables, confidence badge); no LLM call required
2. **deliver_slack** — sends via `slack_sdk` `AsyncWebClient` with Block Kit blocks for rich formatting (checks `SLACK_MCP_ENABLED` + `SLACK_BOT_TOKEN` first); reads channel from state, config, or fallback
3. **deliver_email** — sends via `aiosmtplib` with TLS (checks `EMAIL_MCP_ENABLED` + `EMAIL_SMTP_HOST` first); reads recipient from state, config, or fallback
4. **confirm_delivery** — logs final delivery status; fail-open design

### Source Attribution Pipeline

Retrieved documents carry metadata through the entire RAG pipeline:

1. **retrieve_context** returns documents with `title`, `source`, and `score` metadata
2. **analyze** formats each document with a `[Document N — title (relevance: X.XX)]` header
3. The LLM prompt instructs the model to populate `sources` from these headers
4. A fallback mechanism (`_sources_from_context`) guarantees sources are always present, even if the LLM omits them

### Memory Distribution

| Data | Store | Access Pattern |
|------|-------|---------------|
| Conversation state | DynamoDB (checkpointer) | LangGraph native |
| Cross-session memory | DynamoDB (LangMem) | Namespace + key |
| User accounts | DynamoDB (users) | PK: user_id, GSI: email |
| Conversation costs | DynamoDB (conversation_costs) | PK: session_id, atomic counters |
| Agent execution logs | DynamoDB (agent_execution_logs) | PK: log_id, GSIs: session_id, agent_name |
| Document embeddings | OpenSearch (k-NN) | Similarity search |
| Temporal facts | Redis sorted sets | ZRANGEBYSCORE |
| Fact audit trail | Redis Streams | Append-only |
| Cache / rate limits | Redis | TTL-based |
| Prompt cache | Redis | TTL 1h |
| Evaluation records | DynamoDB | Per-run DeepEval scores |
| Analysis reports | DynamoDB | Aggregated quality trends |
| Prompt proposals | DynamoDB | LLM-generated improvements |
| Quality snapshots | Redis sorted sets | Time-series quality data |

> Full diagram: [`docs/architecture.md`](docs/architecture.md) (render at [eraser.io](https://app.eraser.io))
> Database schema: [`docs/db-schema.dbml`](docs/db-schema.dbml) (render at [dbdiagram.io](https://dbdiagram.io))

## Tech Stack

| Layer | Technology |
|-------|-----------|
| LLM | AWS Bedrock — Claude Sonnet 4, Google Vertex AI — Gemini 2.0 Flash |
| Embeddings | Amazon Titan Embed v2 |
| Orchestration | LangGraph (StateGraph) — Supervisor, Brain, Voice agents |
| Abstraction | LangChain (`langchain_core`, `langchain_aws`, `langchain_google_genai`) |
| API | FastAPI + Pydantic v2 |
| Authentication | JWT (PyJWT + bcrypt) + API key dual auth |
| Content Safety | Bedrock Guardrails + Vertex AI Safety Filters |
| API Security | Dual auth + slowapi rate limiting + security headers |
| Delivery | Slack (`slack_sdk` AsyncWebClient) + Email (`aiosmtplib` async SMTP) — config-gated |
| Database | DynamoDB, OpenSearch Serverless, Redis |
| Observability | LangSmith + DeepEval + Confident AI + CloudWatch + OpenTelemetry + Jaeger + structlog |
| Package Manager | uv |
| Testing | pytest + moto + fakeredis + DeepEval |
| Infrastructure | Docker + LocalStack + AWS CDK |

## Quick Start

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (package manager)
- Docker & Docker Compose
- AWS CLI (for LocalStack)

### Installation

```bash
# Clone the repository
git clone https://github.com/bcolinad/research-analyst-agent.git
cd research-analyst-agent

# Start infrastructure (LocalStack, Redis, OpenSearch)
make docker-up

# Install dependencies, copy .env, run migrations
make setup

# Start the development server
make dev
```

The API will be available at `http://localhost:8000` with interactive Swagger docs at `/docs`.

> **Note:** Swagger (`/docs`) and ReDoc (`/redoc`) are automatically disabled in production (`APP_ENV=production`).

### Configuration

Copy `.env.example` to `.env` and set the required values:

```bash
cp .env.example .env
```

| Variable | Description | Required |
|----------|-------------|----------|
| `AWS_REGION` | AWS region for Bedrock, DynamoDB, OpenSearch | Yes |
| `REDIS_URL` | Redis connection string | Yes |
| `OPENSEARCH_ENDPOINT` | OpenSearch cluster endpoint | Yes |
| `OPENSEARCH_PASSWORD` | OpenSearch password (hardcoded defaults rejected in production) | Yes |
| `JWT_SECRET_KEY` | JWT signing secret (min 32 chars in production) | Production |
| `ADMIN_EMAIL` | Admin user email seeded on startup | No |
| `ADMIN_PASSWORD` | Admin user password seeded on startup | No |
| `API_KEY` | API key for `X-API-Key` header auth (fallback to JWT) | Optional |
| `COST_PRICING_CONFIG_RAW` | Pipe-separated pricing per model (see `.env`) | No |
| `BEDROCK_GUARDRAIL_ID` | Bedrock guardrail ID for content safety | No |
| `API_RATE_LIMIT_RESEARCH` | Max research requests per minute per IP (default: 10) | No |
| `API_RATE_LIMIT_MODELS` | Max model-list requests per minute per IP (default: 30) | No |
| `ALLOWED_MODEL_IDS` | Pipe-separated model ID allowlist (e.g. `model-a\|model-b`); empty = allow all | No |
| `LANGSMITH_API_KEY` | LangSmith tracing key | Production only |
| `DEEPEVAL_API_KEY` | DeepEval LLM evaluation key (also pushes results to Confident AI dashboard) | Optional |
| `GOOGLE_CREDENTIALS_FILE` | Path to Google service-account JSON key | If using Vertex AI |
| `GOOGLE_PROJECT` | Google Cloud project for Vertex AI | If using Vertex AI |
| `GOOGLE_LOCATION` | Vertex AI region (default: `us-central1`) | No |
| `SELF_IMPROVEMENT_ENABLED` | Enable background evaluation pipeline (default: `false`) | No |
| `SELF_IMPROVEMENT_EVAL_SAMPLE_RATE` | Fraction of runs to evaluate (default: `0.1`) | No |
| `API_RATE_LIMIT_SELF_IMPROVEMENT` | Max self-improvement requests/min (default: `20`) | No |
| `SLACK_MCP_ENABLED` | Enable Slack MCP integration (default: `false`) | No |
| `SLACK_BOT_TOKEN` | Slack bot token for sending messages | If Slack enabled |
| `SLACK_DEFAULT_CHANNEL` | Default Slack channel for delivery (default: `research-updates`) | No |
| `EMAIL_MCP_ENABLED` | Enable Email MCP integration (default: `false`) | No |
| `EMAIL_SMTP_HOST` | SMTP server hostname | If Email enabled |
| `EMAIL_SMTP_PORT` | SMTP server port (default: `587`) | No |
| `EMAIL_SMTP_USER` | SMTP authentication username | If Email enabled |
| `EMAIL_SMTP_PASSWORD` | SMTP authentication password | If Email enabled |
| `EMAIL_FROM_ADDRESS` | Sender email address | If Email enabled |

> **Note:** The LLM model ID is passed in the API request body (`llm_client_model_id` field), not via environment variables. Use `GET /api/v1/models` to list available models. An optional `llm_client_model_fallback_id` enables automatic fallback when the primary model is unavailable.

See [`.env.example`](.env.example) for all available variables.

## Usage

### Authenticate

```bash
# Login to get JWT tokens
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "admin@example.com", "password": "changeme"}'
# -> {"access_token": "...", "refresh_token": "...", "token_type": "bearer"}

# Refresh tokens
curl -X POST http://localhost:8000/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token": "<refresh_token>"}'
```

### Submit a Research Query

```bash
# Full flow (research + delivery via Supervisor — intent auto-classified)
curl -X POST http://localhost:8000/api/v1/agents/supervisor \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -d '{
    "query": "Research AI trends and send results to user@example.com and #general",
    "max_iterations": 3,
    "llm_client_type": "bedrock",
    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
    "llm_client_model_fallback_id": "us.anthropic.claude-haiku-4-5-20251001-v1:0"
  }'

# Research only (no delivery)
curl -X POST http://localhost:8000/api/v1/agents/brain \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -d '{
    "query": "What are the latest developments in quantum computing?",
    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0"
  }'
```

> Use `Authorization: Bearer <token>` (preferred) or `X-API-Key` header. In local development with no auth configured, both are optional.

### Postman

Import the collection and environment from the `postman/` directory for a pre-configured API testing experience with auto-token management.

### Response

The agent returns a structured `SupervisorResponse`:

```json
{
  "session_id": "01JEXAMPLE",
  "status": "completed",
  "intent": "research_and_delivery",
  "clarification_needed": null,
  "summary": "Quantum computing has seen significant advances in...",
  "key_findings": [
    "IBM announced a 1,121-qubit processor...",
    "Google achieved quantum error correction milestone..."
  ],
  "temporal_changes": [
    {
      "entity": "IBM",
      "attribute": "qubit_count",
      "old_value": "433",
      "new_value": "1121",
      "valid_from": "2023-12-04T00:00:00",
      "source": "IBM Research Blog"
    }
  ],
  "confidence": 0.85,
  "sources": [
    {
      "title": "IBM Quantum Roadmap",
      "snippet": "...",
      "relevance_score": 0.92
    }
  ],
  "topic": "quantum computing",
  "generated_at": "2026-02-28T12:00:00",
  "routed_agents": ["brain", "voice"],
  "routing_decision": "Intent classified as 'research_and_delivery'. Extracted email: 'user@example.com', Slack channel: '#general'.",
  "delivery": {
    "slack_delivered": true,
    "email_delivered": true,
    "slack_detail": "Message sent to #general (ts=1234567890.123)",
    "email_detail": "Email sent to user@example.com"
  },
  "agent_logs": [
    {
      "log_id": "01JLOGENTRY",
      "agent_name": "brain",
      "timestamp": "2026-02-28T12:00:00Z",
      "duration_ms": 1500,
      "status": "success"
    }
  ]
}
```

### API Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/api/v1/auth/login` | Public | Authenticate and receive JWT tokens |
| `POST` | `/api/v1/auth/refresh` | Public | Refresh JWT tokens |
| `POST` | `/api/v1/auth/logout` | Required | Logout and blacklist token |
| `POST` | `/api/v1/agents/supervisor` | Required | Full research + delivery flow (Brain -> Voice) |
| `POST` | `/api/v1/agents/brain` | Required | Research only (no delivery) |
| `POST` | `/api/v1/agents/voice` | Required | Direct Voice delivery with provided analysis |
| `GET` | `/api/v1/agents/active` | Required | List registered agents with stats |
| `GET` | `/api/v1/models` | Required | List available LLM models |
| `GET` | `/api/v1/conversations` | Required | List past conversations |
| `GET` | `/api/v1/conversations/{id}` | Required | Get conversation details |
| `DELETE` | `/api/v1/conversations/{id}` | Required | Delete a conversation |
| `GET` | `/api/v1/costs` | Required | List cost history |
| `GET` | `/api/v1/costs/summary` | Required | Get usage summary |
| `GET` | `/api/v1/costs/{session_id}` | Required | Get session cost |
| `GET` | `/health` | Public | Health check |
| `GET` | `/api/v1/self-improvement/evaluations` | Required | List evaluation records |
| `GET` | `/api/v1/self-improvement/evaluations/{id}` | Required | Get evaluation by ID |
| `POST` | `/api/v1/self-improvement/evaluations/trigger` | Required | Trigger evaluation for session |
| `POST` | `/api/v1/self-improvement/analysis/reports` | Required | Generate analysis report |
| `GET` | `/api/v1/self-improvement/analysis/reports` | Required | List analysis reports |
| `GET` | `/api/v1/self-improvement/analysis/reports/{id}` | Required | Get report by ID |
| `GET` | `/api/v1/self-improvement/analysis/quality-history` | Required | Quality metrics over time |
| `POST` | `/api/v1/self-improvement/proposals` | Required | Generate prompt proposal |
| `GET` | `/api/v1/self-improvement/proposals` | Required | List proposals |
| `GET` | `/api/v1/self-improvement/proposals/{id}` | Required | Get proposal with full diff |
| `POST` | `/api/v1/self-improvement/proposals/{id}/review` | Required | Approve/reject proposal |
| `POST` | `/api/v1/self-improvement/proposals/{id}/revalidate-safety` | Required | Re-run safety validation |

## Development

```bash
make dev            # Start API server with hot reload
make test           # Unit tests (>= 85% coverage)
make test-all       # Unit + integration + e2e + regression + LLM evals
make lint           # Ruff + MyPy strict
make format         # Auto-fix formatting
make check          # Format + lint + test (run before every commit)
make docker-up      # Start infrastructure
make docker-down    # Stop infrastructure
make migrate        # Run Alembic migrations
make migrate-create # Create new migration
```

### Observability

The app is instrumented with OpenTelemetry. Traces and metrics are sent to an OTel Collector, which forwards traces to **Jaeger** for visualization.

1. Start infrastructure: `make docker-up`
2. Open [http://localhost:16686](http://localhost:16686) — Jaeger UI
3. Send a request to the API
4. In Jaeger, select service `research-analyst-agent` and click **Find Traces**

You'll see distributed traces covering HTTP requests, LLM calls, database queries, and tool invocations.

### Testing

| Level | Directory | Command | Tools |
|-------|-----------|---------|-------|
| Unit | `tests/unit/` | `make test` | moto, fakeredis, unittest.mock |
| Integration | `tests/integration/` | `make test-integration` | Docker services |
| E2E | `tests/e2e/` | `make test-e2e` | Full stack |
| Regression | `tests/regression/` | `make test-regression` | Never deleted |
| LLM Evals | `tests/evals/` | `make test-evals` | DeepEval |

Coverage gate: **85% minimum**, enforced in CI.

## Project Structure

```
src/
  app.py                    # FastAPI application + middleware wiring
  config.py                 # Pydantic Settings (incl. security + MCP config)
  core/
    exceptions.py           # Exception hierarchy
    types.py                # AnalysisResult, domain types
  agents/
    base.py                 # AgentMetadata, AgentWrapper
    registry.py             # Singleton agent registry
    supervisor/
      graph.py              # Supervisor StateGraph (classify_intent -> route -> invoke_brain -> invoke_voice -> finalize)
      state.py              # SupervisorState (query, intent, extracted_email, extracted_slack_channel, brain_result, voice_result, ...)
      prompts/              # Prompt templates (classify_intent)
    brain/
      graph.py              # Brain StateGraph (intake -> research -> retrieve -> analyze -> format)
      state.py              # BrainState definition
      prompts/              # Prompt templates (research, analysis, map-reduce)
      nodes/                # Graph nodes (intake, research, analyze, ...)
      tools/                # Agent tools (search, query, store, context)
    voice/
      graph.py              # Voice StateGraph (prepare -> slack -> email -> confirm)
      state.py              # VoiceState (query, llm_client_type, llm_client_model_id, llm_client_model_fallback_id, analysis_result, ...)
      prompts/              # Prompt templates (format_message)
      nodes/                # Graph nodes (prepare_delivery, deliver_slack, deliver_email, confirm)
      tools/                # MCP tools (slack_send, slack_search, email_send, email_search)
  api/
    auth/                   # JWT authentication (passwords, jwt_handler, repository, dependencies)
    routes/                 # FastAPI route handlers (auth, agents, models, health, conversations, costs)
    schemas/                # Request/response Pydantic models (incl. auth, agents schemas)
    middleware/
      auth.py               # API key + JWT Bearer middleware
      rate_limiter.py       # slowapi rate limiter (per-endpoint limits)
      security_headers.py   # Response security headers (OWASP)
      error_handler.py      # Structured error handling
  memory/                   # DynamoDB checkpointer, memory store
  integrations/
    llm.py                  # Multi-provider LLM abstraction (invoke, fallback, allowlist, guardrails, safety)
    cost_tracker.py         # Per-conversation token usage and cost tracking (DynamoDB)
    guardrails.py           # AWS Bedrock Guardrails (content filters, PII, denied topics)
    prompt_caching.py       # Anthropic prompt caching on Bedrock
    prompt_management.py    # Cloud prompt management (Bedrock/Vertex AI -> Redis -> local fallback)
  services/
    agent_logger.py         # Agent execution logging (DynamoDB)
  self_improvement/         # Self-improvement pipeline
    evaluation/             # DeepEval metrics, DynamoDB persistence, LangSmith feedback
    analysis/               # Pattern detection, quality tracking (Redis), report generation
    prompts/                # Proposal generation (LLM), safety validation, human review
  observability/            # Logging, tracing, metrics
tests/                      # Unit, integration, e2e, regression, evals
postman/                    # Postman collection + environment
docs/
  architecture.md           # Eraser.io diagram-as-code
  db-schema.dbml            # dbdiagram.io schema
```
## Security

The API implements several OWASP Top 10 security controls:

| Control | Implementation |
|---------|---------------|
| **Authentication** | JWT Bearer tokens (PyJWT + bcrypt) with refresh rotation; API key fallback (`hmac.compare_digest`) |
| **Content Safety** | Bedrock Guardrails (content filters, PII anonymization, denied topics); Vertex AI Safety Filters |
| **Rate Limiting** | Per-endpoint limits via slowapi (10/min research, 30/min models) |
| **Security Headers** | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, HSTS (production) |
| **Model Allowlist** | `ALLOWED_MODEL_IDS` restricts which LLM models callers can use |
| **Input Validation** | `max_iterations` capped at 5, query length bounded |
| **Prompt Injection Defense** | System prompts + Bedrock prompt attack filter (HIGH strength) |
| **Secrets Hardening** | `JWT_SECRET_KEY` min 32 chars in production; default OpenSearch password rejected |
| **Cost Monitoring** | Per-conversation token usage and cost tracking in DynamoDB |
| **Swagger in Production** | `/docs` and `/redoc` disabled when `APP_ENV=production` |

## Documentation

- **API Docs** — `http://localhost:8000/docs` (Swagger, auto-generated; disabled in production)
- **Jaeger UI** — `http://localhost:16686` (distributed trace visualization)
- **Architecture** — [`docs/architecture.md`](docs/architecture.md) (render at [eraser.io](https://app.eraser.io))
- **Database Schema** — [`docs/db-schema.dbml`](docs/db-schema.dbml) (render at [dbdiagram.io](https://dbdiagram.io))

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow, coding conventions, and PR checklist.

## Author

**Brandon Colina** — [bcolinad@gmail.com](mailto:bcolinad@gmail.com) — [LinkedIn](https://www.linkedin.com/in/bcolinad/)

## License

This project is licensed under the MIT License. See the [`LICENSE`](LICENSE) file for details.
