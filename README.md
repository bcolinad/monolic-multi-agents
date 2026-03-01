# Research Analyst Agent

An autonomous AI research agent that investigates topics, retrieves knowledge from multiple data stores, tracks how facts evolve over time, and delivers structured analysis — all orchestrated by a single LangGraph state machine running on AWS Bedrock.

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776AB.svg)](https://www.python.org/downloads/)
[![Build](https://img.shields.io/github/actions/workflow/status/bcolinad/research-analyst-agent/test.yml?branch=main&label=tests)](https://github.com/bcolinad/research-analyst-agent/actions)
[![Coverage](https://img.shields.io/badge/coverage-%E2%89%A585%25-brightgreen.svg)]()

## About

Most research tasks require pulling information from scattered sources, comparing what changed over time, and synthesizing it into something actionable. This agent — internally called **"The Brain"** — does that end-to-end: you submit a query, it plans a research strategy, retrieves documents and temporal facts, synthesizes an analysis with confidence scoring, and delivers results via Email or Slack.

Built with **LangChain** (abstraction layer) and **LangGraph** (orchestration) on top of **AWS Bedrock** (Claude Sonnet 4), it uses a multi-store memory architecture — DynamoDB for session state, OpenSearch for semantic search, and Redis for temporal fact tracking.

## Features

- **Autonomous research loop** — plans search queries, retrieves context, and iterates up to 3 times until confident
- **Temporal fact tracking** — stores facts with bi-temporal metadata (valid_from/to, recorded_at) and tracks how entities change over time
- **Multi-store retrieval** — semantic search (OpenSearch k-NN), time-range queries (Redis sorted sets), and user context in a single step
- **RAG source attribution** — every retrieved document carries metadata (title, source, relevance score) through the entire pipeline; the LLM is instructed to cite sources, and a fallback mechanism guarantees sources are always present in the response
- **Map-reduce for large context** — when retrieved documents exceed a threshold (default 5), a map phase summarizes each chunk before a reduce phase synthesizes the final analysis, avoiding token limit issues
- **Structured output** — every run produces a typed `AnalysisResult` with summary, key findings, temporal changes, confidence score, and sources
- **Confidence-aware** — the agent assesses its own confidence and can loop back for more research when information is insufficient
- **Multi-provider LLM support** — supports AWS Bedrock (Claude Sonnet 4) and Google Vertex AI (Gemini 2.0 Flash) with automatic fallback to a secondary model
- **Delivery via MCP** — results are sent through Email MCP and Slack MCP (fail-open, errors logged but never block the response)
- **API security** — API key authentication, per-endpoint rate limiting, security headers, model ID allowlist, and prompt injection defense (OWASP Top 10)
- **Full observability** — LangSmith tracing, DeepEval LLM evaluation (with Confident AI dashboard), CloudWatch metrics, OpenTelemetry + Jaeger distributed tracing, and structured JSON logging with token usage and latency tracking

## Architecture

```
Client → [Auth + Rate Limit + Security Headers] → FastAPI → LangGraph StateGraph ("The Brain")
                                                                │
                        intake → research → retrieve_context → analyze → format_output → deliver
                                                  │                │
                                   [search_knowledge_base]   [store_fact]
                                   [query_temporal_facts]     (map-reduce
                                   [get_user_context]          for large
                                                               doc sets)
```

1. **Middleware** — API key auth, per-endpoint rate limiting, security response headers
2. **intake** — validates and extracts the research topic
3. **research** — the configured LLM plans search queries, entities, and time ranges (supports Bedrock and Vertex AI with automatic fallback)
4. **retrieve_context** — calls 3 tools in parallel: OpenSearch k-NN, Redis sorted sets, user context cache
5. **analyze** — synthesizes all context into a structured JSON analysis with source attribution; uses map-reduce when documents exceed threshold
6. **format_output** — validates into a typed Pydantic `AnalysisResult`
7. **deliver** — sends via Email MCP + Slack MCP

The analyze node can loop back to research (max iterations configurable per request, capped at 5) if it determines more information is needed.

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
| Document embeddings | OpenSearch (k-NN) | Similarity search |
| Temporal facts | Redis sorted sets | ZRANGEBYSCORE |
| Fact audit trail | Redis Streams | Append-only |
| Cache / rate limits | Redis | TTL-based |

> Full diagram: [`docs/architecture.md`](docs/architecture.md) (render at [eraser.io](https://app.eraser.io))
> Database schema: [`docs/db-schema.dbml`](docs/db-schema.dbml) (render at [dbdiagram.io](https://dbdiagram.io))

## Tech Stack

| Layer | Technology |
|-------|-----------|
| LLM | AWS Bedrock — Claude Sonnet 4, Google Vertex AI — Gemini 2.0 Flash |
| Embeddings | Amazon Titan Embed v2 |
| Orchestration | LangGraph (StateGraph) |
| Abstraction | LangChain (`langchain_core`, `langchain_aws`, `langchain_google_genai`) |
| API | FastAPI + Pydantic v2 |
| API Security | API key auth + slowapi rate limiting + security headers |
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
| `API_KEY` | API key for `X-API-Key` header auth; empty = auth disabled | Production |
| `API_RATE_LIMIT_RESEARCH` | Max research requests per minute per IP (default: 10) | No |
| `API_RATE_LIMIT_MODELS` | Max model-list requests per minute per IP (default: 30) | No |
| `ALLOWED_MODEL_IDS` | Pipe-separated model ID allowlist (e.g. `model-a\|model-b`); empty = allow all | No |
| `LANGSMITH_API_KEY` | LangSmith tracing key | Production only |
| `DEEPEVAL_API_KEY` | DeepEval LLM evaluation key (also pushes results to Confident AI dashboard) | Optional |
| `GOOGLE_CREDENTIALS_FILE` | Path to Google service-account JSON key | If using Vertex AI |
| `GOOGLE_PROJECT` | Google Cloud project for Vertex AI | If using Vertex AI |
| `GOOGLE_LOCATION` | Vertex AI region (default: `us-central1`) | No |

> **Note:** The LLM model ID is passed in the API request body (`llm_client_model_id` field), not via environment variables. Use `GET /api/v1/models` to list available models. An optional `llm_client_model_fallback_id` enables automatic fallback when the primary model is unavailable.

See [`.env.example`](.env.example) for all available variables.

## Usage

### Submit a Research Query

```bash
curl -X POST http://localhost:8000/api/v1/research \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{
    "query": "What are the latest developments in quantum computing?",
    "user_id": "user-123",
    "max_iterations": 3,
    "llm_client_type": "bedrock",
    "llm_client_model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
    "llm_client_model_fallback_id": "us.anthropic.claude-haiku-4-5-20251001-v1:0"
  }'
```

> The `X-API-Key` header is required when `API_KEY` is configured. Omit it in local development if `API_KEY` is unset.

### Response

The agent returns a structured `AnalysisResult`:

```json
{
  "session_id": "01JEXAMPLE",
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
  "generated_at": "2026-02-28T12:00:00"
}
```

### API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/research` | Submit a research query |
| `GET` | `/api/v1/models` | List available LLM models |
| `GET` | `/health` | Health check |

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
  config.py                 # Pydantic Settings (incl. security config)
  core/
    exceptions.py           # Exception hierarchy
    types.py                # AnalysisResult, domain types
  agent/
    graph.py                # LangGraph StateGraph
    state.py                # Agent state definition
    prompts/                # Prompt templates (system + user + shared constraints)
    nodes/                  # Graph nodes (intake, research, analyze, ...)
    tools/                  # Agent tools (search, query, store, context)
  api/
    routes/                 # FastAPI route handlers (research, models, health)
    schemas/                # Request/response Pydantic models
    middleware/
      auth.py               # API key authentication (X-API-Key header)
      rate_limiter.py        # slowapi rate limiter (per-endpoint limits)
      security_headers.py    # Response security headers (OWASP)
      error_handler.py       # Structured error handling
  memory/                   # DynamoDB checkpointer, memory store
  integrations/
    bedrock.py              # AWS Bedrock client
    llm.py                  # Multi-provider LLM abstraction (invoke, fallback, allowlist)
  observability/            # Logging, tracing, metrics
tests/                      # Unit, integration, e2e, regression, evals
docs/
  architecture.md           # Eraser.io diagram-as-code
  db-schema.dbml            # dbdiagram.io schema
```
## Security

The API implements several OWASP Top 10 security controls:

| Control | Implementation |
|---------|---------------|
| **Authentication** | API key via `X-API-Key` header (`hmac.compare_digest` for constant-time comparison) |
| **Rate Limiting** | Per-endpoint limits via slowapi (10/min research, 30/min models) |
| **Security Headers** | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, HSTS (production) |
| **Model Allowlist** | `ALLOWED_MODEL_IDS` restricts which LLM models callers can use |
| **Input Validation** | `max_iterations` capped at 5, query length bounded |
| **Prompt Injection Defense** | System prompts instruct the LLM to treat user input as data only |
| **Secrets Hardening** | Default OpenSearch password rejected in production; `API_KEY` required in production |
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
