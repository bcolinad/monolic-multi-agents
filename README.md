# Research Analyst Agent

Single AI research agent ("The Brain") built with LangChain + LangGraph on AWS Bedrock (Claude Sonnet 4). Researches topics, retrieves knowledge, tracks the evolution of facts over time, and produces structured analysis.

## Architecture

```
Client -> FastAPI -> LangGraph StateGraph ("The Brain")
                         |
         intake -> research -> retrieve_context -> analyze -> format_output -> deliver
                                    |                              |
                        [search_knowledge_base]          [store_fact]
                        [query_temporal_facts]
                        [get_user_context]
```

**Memory Distribution:**
- DynamoDB: Session checkpoints, cross-session memory (LangMem)
- OpenSearch: Document embeddings, semantic search (k-NN)
- Redis: Temporal facts (sorted sets), audit trail (Streams), cache (TTL)

**Delivery:** Email MCP + Slack MCP

## Tech Stack

| Layer | Technology |
|-------|-----------|
| LLM | AWS Bedrock — Claude Sonnet 4 |
| Embeddings | Amazon Titan Embed v2 |
| Orchestration | LangGraph (StateGraph) |
| Abstraction | LangChain (langchain_core, langchain_aws, langchain_community) |
| API | FastAPI + Pydantic v2 |
| Database | DynamoDB, OpenSearch Serverless, Redis |
| Observability | LangSmith + DeepEval + CloudWatch + structlog |
| Package Manager | uv |
| Testing | pytest + moto + fakeredis + DeepEval |
| Infrastructure | Docker + LocalStack + AWS CDK |

## Quick Start

### Prerequisites

- Python 3.12+
- [uv](https://docs.astral.sh/uv/) (package manager)
- Docker & Docker Compose
- AWS CLI (for LocalStack)

### Setup

```bash
# Clone and enter project
cd research-analyst-agent

# Start infrastructure (LocalStack, Redis, OpenSearch)
make docker-up

# Install dependencies and configure
make setup

# Start development server
make dev
```

The API will be available at `http://localhost:8000` with Swagger docs at `/docs`.

### Environment Variables

Copy `.env.example` to `.env` and configure:

```bash
cp .env.example .env
```

Key variables:
- `BEDROCK_MODEL_ID` — Claude model ID
- `LANGSMITH_API_KEY` — LangSmith tracing (required in production)
- `DEEPEVAL_API_KEY` — LLM evaluation

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/api/v1/research` | Submit a research query |
| `GET` | `/health` | Health check |

### Example Request

```bash
curl -X POST http://localhost:8000/api/v1/research \
  -H "Content-Type: application/json" \
  -d '{
    "query": "What are the latest developments in quantum computing?",
    "user_id": "user-123",
    "max_iterations": 3
  }'
```

## Development

```bash
make dev          # Local API server with hot reload
make test         # Unit tests (>= 85% coverage)
make test-unit    # Unit tests only
make lint         # Ruff + MyPy
make format       # Auto-fix lint + format
make docker-up    # Start infrastructure
make docker-down  # Stop infrastructure
make migrate      # Run database migrations
```

## Testing

| Level | Directory | Command | Tools |
|-------|-----------|---------|-------|
| Unit | `tests/unit/` | `make test` | moto, fakeredis, unittest.mock |
| Integration | `tests/integration/` | `make test-integration` | Docker services |
| E2E | `tests/e2e/` | via CI | Full stack |
| Regression | `tests/regression/` | with unit tests | Never deleted |
| LLM Evals | `tests/evals/` | via CI | DeepEval |

Coverage gate: **85% minimum** (enforced in CI).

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
  conftest.py               # Shared fixtures
  unit/                     # Unit tests with moto/fakeredis
  integration/              # Docker service tests
  e2e/                      # Full stack tests
  regression/               # Bug fix regression tests
  evals/                    # DeepEval LLM evaluations
docker/
  Dockerfile                # Multi-stage production build
  docker-compose.yml        # LocalStack, Redis, OpenSearch
docs/
  architecture.md           # Eraser.io diagram-as-code
  db-schema.dbml            # dbdiagram.io schema
```

## Documentation

- **API Docs:** `http://localhost:8000/docs` (Swagger)
- **Architecture:** `docs/architecture.md` (render at eraser.io)
- **Database Schema:** `docs/db-schema.dbml` (render at dbdiagram.io)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development workflow, conventions, and how to submit pull requests.

## Author

**Brandon Colina** — [bcolinad@gmail.com](mailto:bcolinad@gmail.com) — [LinkedIn](https://www.linkedin.com/in/bcolinad/)

## License

MIT
