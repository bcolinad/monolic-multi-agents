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
- **Structured output** — every run produces a typed `AnalysisResult` with summary, key findings, temporal changes, confidence score, and sources
- **Confidence-aware** — the agent assesses its own confidence and can loop back for more research when information is insufficient
- **Delivery via MCP** — results are sent through Email MCP and Slack MCP (fail-open, errors logged but never block the response)
- **Full observability** — LangSmith tracing, DeepEval LLM evaluation, CloudWatch metrics, and structured JSON logging

## Architecture

```
Client → FastAPI → LangGraph StateGraph ("The Brain")
                        │
        intake → research → retrieve_context → analyze → format_output → deliver
                                  │                │
                   [search_knowledge_base]   [store_fact]
                   [query_temporal_facts]
                   [get_user_context]
```

1. **intake** — validates and extracts the research topic
2. **research** — Claude Sonnet 4 plans search queries, entities, and time ranges
3. **retrieve_context** — calls 3 tools in parallel: OpenSearch k-NN, Redis sorted sets, user context cache
4. **analyze** — synthesizes all context into a structured JSON analysis
5. **format_output** — validates into a typed Pydantic `AnalysisResult`
6. **deliver** — sends via Email MCP + Slack MCP

The analyze node can loop back to research (max 3 iterations) if it determines more information is needed.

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
| LLM | AWS Bedrock — Claude Sonnet 4 |
| Embeddings | Amazon Titan Embed v2 |
| Orchestration | LangGraph (StateGraph) |
| Abstraction | LangChain (`langchain_core`, `langchain_aws`, `langchain_community`) |
| API | FastAPI + Pydantic v2 |
| Database | DynamoDB, OpenSearch Serverless, Redis |
| Observability | LangSmith + DeepEval + CloudWatch + OpenTelemetry + Jaeger + structlog |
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

### Configuration

Copy `.env.example` to `.env` and set the required values:

```bash
cp .env.example .env
```

| Variable | Description | Required |
|----------|-------------|----------|
| `BEDROCK_MODEL_ID` | Claude model ID for the research agent | Yes |
| `AWS_REGION` | AWS region for Bedrock, DynamoDB, OpenSearch | Yes |
| `REDIS_URL` | Redis connection string | Yes |
| `OPENSEARCH_ENDPOINT` | OpenSearch cluster endpoint | Yes |
| `LANGSMITH_API_KEY` | LangSmith tracing key | Production only |
| `DEEPEVAL_API_KEY` | DeepEval LLM evaluation key | Optional |

See [`.env.example`](.env.example) for all available variables.

## Usage

### Submit a Research Query

```bash
curl -X POST http://localhost:8000/api/v1/research \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What are the latest developments in quantum computing?",
    "user_id": "user-123",
    "max_iterations": 3
  }'
```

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
tests/                      # Unit, integration, e2e, regression, evals
docs/
  architecture.md           # Eraser.io diagram-as-code
  db-schema.dbml            # dbdiagram.io schema
```
## Documentation

- **API Docs** — `http://localhost:8000/docs` (Swagger, auto-generated)
- **Jaeger UI** — `http://localhost:16686` (distributed trace visualization)
- **Architecture** — [`docs/architecture.md`](docs/architecture.md) (render at [eraser.io](https://app.eraser.io))
- **Database Schema** — [`docs/db-schema.dbml`](docs/db-schema.dbml) (render at [dbdiagram.io](https://dbdiagram.io))

## Contributing

Contributions are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow, coding conventions, and PR checklist.

## Author

**Brandon Colina** — [bcolinad@gmail.com](mailto:bcolinad@gmail.com) — [LinkedIn](https://www.linkedin.com/in/bcolinad/)

## License

This project is licensed under the MIT License. See the [`LICENSE`](LICENSE) file for details.
