# Architecture — Research Analyst Agent

> Render at [https://app.eraser.io](https://app.eraser.io) using diagram-as-code.

```eraser
// Research Analyst Agent — System Architecture

Client [shape: user]

// Security Middleware Layer
Middleware [shape: rectangle, color: red, label: "Security Middleware"] {
  JWT Auth [shape: rounded, label: "JWT Auth\n(Bearer Token)"]
  API Key Auth [shape: rounded, label: "API Key Auth\n(X-API-Key, fallback)"]
  Rate Limiter [shape: rounded, label: "Rate Limiter\n(slowapi)"]
  Security Headers [shape: rounded, label: "Security Headers\n(OWASP)"]
}

FastAPI [shape: rectangle, color: green] {
  POST /api/v1/auth/login
  POST /api/v1/auth/refresh
  POST /api/v1/research
  GET /api/v1/models
  GET /health
}

// LLM Abstraction Layer
LLM Router [shape: rectangle, color: yellow, label: "LLM Router\n(invoke_llm_with_fallback)"] {
  Model Allowlist [shape: rounded, label: "Model Allowlist\nValidation"]
  Primary Model [shape: rounded, label: "Primary Model\nInvocation"]
  Fallback Model [shape: rounded, label: "Fallback Model\n(auto)"]
  Response Logger [shape: rounded, label: "Response Logger\n(tokens, latency,\nthinking blocks)"]
  Cost Tracker [shape: rounded, label: "Cost Tracker\n(DynamoDB atomic)"]
}

// Safety & Guardrails
Bedrock Guardrails [shape: rectangle, color: red, label: "Bedrock Guardrails\n(content filters, PII,\ndenied topics)"]
Vertex Safety [shape: rectangle, color: red, label: "Vertex AI Safety\n(harm categories)"]

// Prompt Management
Prompt Manager [shape: rectangle, color: purple, label: "Prompt Management\n(Cloud → Redis → Local)"]

Research Agent [shape: rectangle, color: blue, label: "The Brain (LangGraph StateGraph)"] {
  intake [shape: rounded]
  research [shape: rounded]
  retrieve_context [shape: rounded]
  analyze [shape: rounded, label: "analyze\n(map-reduce\nfor large sets)"]
  format_output [shape: rounded]
  deliver [shape: rounded]
  error_handler [shape: rounded]
}

// Source Attribution
Source Attribution [shape: rectangle, color: green, label: "Source Attribution Pipeline"] {
  Doc Headers [shape: rounded, label: "Document Headers\n[Doc N — title\n(relevance: X.XX)]"]
  LLM Sources [shape: rounded, label: "LLM Extracts\nSources from Headers"]
  Fallback Sources [shape: rounded, label: "Fallback:\n_sources_from_context()"]
}

// Tools
search_knowledge_base [shape: diamond, color: purple]
query_temporal_facts [shape: diamond, color: purple]
store_fact [shape: diamond, color: purple]
get_user_context [shape: diamond, color: purple]

// External Services — LLM Providers
AWS Bedrock [shape: cloud, label: "Claude Sonnet 4\n(ChatBedrock)"]
Vertex AI [shape: cloud, label: "Gemini 2.0 Flash\n(ChatGoogleGenerativeAI)"]
Titan Embeddings [shape: cloud, label: "Titan Embed v2\n(BedrockEmbeddings)"]

// Data Stores
DynamoDB [shape: cylinder, color: orange] {
  agent_sessions
  langgraph_checkpoints
  langgraph_checkpoint_writes
  memory_store
  users
  conversation_costs
  usage_summary
  evaluation_records
  analysis_reports
  prompt_proposals
}
OpenSearch [shape: cylinder, color: orange, label: "OpenSearch\nServerless (k-NN)"]
Redis [shape: cylinder, color: red] {
  sorted_sets [label: "Sorted Sets\n(Temporal Facts)"]
  streams [label: "Streams\n(Audit Trail)"]
  cache [label: "Cache\n(TTL)"]
  prompt_cache [label: "Prompt Cache\n(TTL 1h)"]
  quality_sets [label: "Sorted Sets\n(Quality Metrics)"]
}

// Delivery
Email MCP [shape: hexagon, color: teal]
Slack MCP [shape: hexagon, color: teal]

// Observability
LangSmith [shape: rectangle, color: gray, label: "LangSmith\n(LLM Tracing)"]
DeepEval [shape: rectangle, color: gray, label: "DeepEval\n(Evaluation)"]
Confident AI [shape: rectangle, color: gray, label: "Confident AI\n(Eval Dashboard)"]
CloudWatch [shape: rectangle, color: gray, label: "CloudWatch\n(Monitoring)"]
OTel Collector [shape: rectangle, color: gray, label: "OTel Collector\n(Infra Tracing + Metrics)"]
Jaeger [shape: rectangle, color: gray, label: "Jaeger\n(Trace UI)"]

// Self-Improvement Pipeline
Self Improvement [shape: rectangle, color: teal, label: "Self-Improvement\nPipeline"] {
  Evaluator [shape: rounded, label: "Evaluator\n(DeepEval metrics)"]
  Pattern Detector [shape: rounded, label: "Pattern Detector\n(trends, errors)"]
  Proposal Generator [shape: rounded, label: "Proposal Generator\n(LLM-driven)"]
  Safety Validator [shape: rounded, label: "Safety Validator\n(Guardrails + Vertex)"]
  Human Review [shape: rounded, label: "Human Review\n(approve/reject)"]
}

Self Improvement API [shape: rectangle, color: green] {
  GET /api/v1/self-improvement/evaluations
  POST /api/v1/self-improvement/analysis/reports
  POST /api/v1/self-improvement/proposals
  POST /api/v1/self-improvement/proposals/:id/review
}

// Connections — Request Path
Client -> Middleware
Middleware -> FastAPI
FastAPI -> Research Agent

// Agent Flow
intake -> research
research -> retrieve_context
retrieve_context -> analyze
analyze -> Source Attribution
Source Attribution -> format_output [label: "complete"]
analyze -> research [label: "needs_more_info"]
format_output -> deliver
deliver -> Client [label: "AnalysisResult"]
intake -> error_handler [label: "error"]
analyze -> error_handler [label: "error"]

// Tools
retrieve_context -> search_knowledge_base
retrieve_context -> query_temporal_facts
retrieve_context -> get_user_context
analyze -> store_fact

// Data Stores
search_knowledge_base -> OpenSearch
query_temporal_facts -> Redis
store_fact -> Redis
get_user_context -> Redis

// LLM calls go through the router
research -> LLM Router
analyze -> LLM Router
LLM Router -> AWS Bedrock
LLM Router -> Vertex AI [label: "alt provider"]
LLM Router -> Cost Tracker [label: "record usage"]
Cost Tracker -> DynamoDB [label: "atomic ADD"]
AWS Bedrock -> Bedrock Guardrails [label: "content safety"]
Vertex AI -> Vertex Safety [label: "harm filters"]
research -> Prompt Manager [label: "fetch prompt"]
analyze -> Prompt Manager [label: "fetch prompt"]
Prompt Manager -> Redis [label: "cache"]
search_knowledge_base -> Titan Embeddings

// State
Research Agent -> DynamoDB [label: "checkpoints"]
deliver -> Email MCP
deliver -> Slack MCP

// Observability
Research Agent -> LangSmith
Research Agent -> CloudWatch
DeepEval -> Confident AI [label: "push results"]
FastAPI -> OTel Collector [label: "traces + metrics"]
Research Agent -> OTel Collector [label: "spans"]
Redis -> OTel Collector [label: "auto-instrumented"]
OpenSearch -> OTel Collector [label: "auto-instrumented"]
OTel Collector -> Jaeger [label: "traces (OTLP)"]

// Self-Improvement Pipeline Connections
Research Agent -> Evaluator [label: "fire-and-forget\n(sampled)"]
Evaluator -> DynamoDB [label: "evaluation_records"]
Evaluator -> LangSmith [label: "post feedback"]
Pattern Detector -> DynamoDB [label: "analysis_reports"]
Pattern Detector -> Redis [label: "quality snapshots"]
Proposal Generator -> LLM Router [label: "generate proposal"]
Proposal Generator -> DynamoDB [label: "prompt_proposals"]
Safety Validator -> Bedrock Guardrails [label: "apply_guardrail"]
Safety Validator -> Vertex Safety [label: "safety check"]
Evaluator -> Pattern Detector [label: "aggregated"]
Pattern Detector -> Proposal Generator [label: "report"]
Proposal Generator -> Safety Validator [label: "validate"]
Safety Validator -> Human Review [label: "pending review"]
FastAPI -> Self Improvement API
Self Improvement API -> Self Improvement
```

## Data Flow

1. **Client** authenticates via POST /api/v1/auth/login → receives JWT tokens. Then sends POST /api/v1/research with query and `Authorization: Bearer <token>` header (or legacy `X-API-Key`)
2. **Middleware** validates JWT Bearer token or API key (dual auth), applies rate limit, attaches security response headers
3. **FastAPI** creates session, invokes LangGraph
4. **intake** validates and extracts topic
5. **research** uses the LLM router (`invoke_llm_with_fallback`) to plan research strategy; router validates model ID against allowlist, invokes the primary model, and falls back to secondary on failure
6. **retrieve_context** calls 3 tools in parallel:
   - `search_knowledge_base` → OpenSearch k-NN (returns docs with title, source, relevance score)
   - `query_temporal_facts` → Redis sorted sets
   - `get_user_context` → Redis cache
7. **analyze** synthesizes all context via the LLM router:
   - **Map-reduce** (>5 documents): each chunk is summarized in parallel, then summaries are reduced into the final analysis
   - **Single-pass** (<=5 documents): all documents processed in one call
   - **Source attribution**: documents are formatted with `[Document N — title (relevance: X.XX)]` headers; LLM is instructed to populate `sources` from these headers; `_sources_from_context` fallback guarantees sources are always present
   - May loop back to **research** if `needs_more_info` (max iterations per request, capped at 5)
   - LLM response metadata (token usage, latency, stop reason, thinking blocks) is logged for observability
   - **Cost tracking**: token usage is recorded per-session in DynamoDB via atomic counters
   - **Content safety**: Bedrock Guardrails filter content (hate, violence, PII, prompt attacks); Vertex AI Safety Filters block harmful categories
8. **format_output** validates into typed `AnalysisResult`
9. **deliver** sends via Email MCP + Slack MCP (fail-open)
10. Response returned to client with security headers
11. **Self-Improvement** (background, sampled): after agent completes, fires evaluation via `asyncio.create_task`:
   - **Evaluator** runs DeepEval metrics (relevancy, faithfulness, hallucination) in a thread pool
   - Persists `EvaluationRecord` to DynamoDB, posts scores as LangSmith feedback
   - **Pattern Detector** (via API) aggregates evaluations over time windows, detects error patterns and quality trends
   - **Proposal Generator** (via API) uses LLM to propose targeted prompt improvements based on analysis reports
   - **Safety Validator** checks proposed prompts through Bedrock Guardrails + Vertex AI Safety Filters
   - **Human Review** (via API) — proposals require explicit approval before any prompt changes take effect

## Security

| OWASP | Control | Implementation |
|-------|---------|---------------|
| A01 | Broken Access Control | Dual auth: JWT Bearer + API key middleware (`hmac.compare_digest`), `Depends(get_current_user)` on protected routes, public path bypass for health/login |
| A02 | Cryptographic Failures | bcrypt password hashing, JWT HS256 signing, constant-time key comparison, `JWT_SECRET_KEY` min 32 chars enforced in production |
| A03 | Injection | Prompt injection defense in system prompts, Bedrock Guardrails prompt attack filter, PII detection/anonymization |
| A04 | Insecure Design | Model ID allowlist, `max_iterations` capped at 5, input length validation, Bedrock content filters (HIGH), Vertex AI safety filters, denied topic policies |
| A05 | Security Misconfiguration | Swagger disabled in production, `API_KEY` or `JWT_SECRET_KEY` required in production, default passwords rejected |
| A07 | Authentication Failures | JWT access/refresh tokens, 401 for missing/expired credentials, refresh token rotation, admin user seeded on startup |
| A09 | Logging Failures | Structured auth event logging, no secrets in logs, cost tracking for usage audit |

### Middleware Stack (execution order)

1. `SecurityHeadersMiddleware` — attaches `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, HSTS (production only)
2. `APIKeyMiddleware` — validates `X-API-Key` header; passes through `Authorization: Bearer` tokens for JWT validation in `Depends(get_current_user)`; disabled when neither `API_KEY` nor `JWT_SECRET_KEY` is set
3. `Depends(get_current_user)` — FastAPI dependency on protected routes: validates JWT Bearer first, falls back to X-API-Key
4. `@limiter.limit(...)` — per-endpoint rate limits via slowapi (configurable via `API_RATE_LIMIT_*` env vars)

## Observability Layers

| Layer | Tool | Scope |
|-------|------|-------|
| LLM Tracing | LangSmith | Agent runs, tool calls, token usage, LLM latency |
| LLM Response Logging | structlog | Per-invocation token counts (`input_tokens`, `output_tokens`), latency, stop reason, thinking block detection |
| LLM Evaluation | DeepEval → Confident AI | Output quality (relevancy, hallucination, faithfulness); results pushed to Confident AI dashboard via `DEEPEVAL_API_KEY` |
| Eval Metadata | DeepEval tests | Each eval captures `input_tokens`, `output_tokens`, `latency_ms`, `stop_reason`, `thinking_text` for debugging |
| Infra Tracing | OpenTelemetry → Jaeger | HTTP requests, DB queries, distributed traces ([localhost:16686](http://localhost:16686)) |
| Infra Metrics | OpenTelemetry | Four Golden Signals (latency, traffic, errors, saturation) |
| Structured Logging | structlog | JSON logs, correlation IDs, CloudWatch ingestion |
| Log Monitoring | CloudWatch | Metrics from logs, alarms, dashboards |

### LLM Response Logging

After each successful LLM invocation, the `_log_llm_response` helper in `src/integrations/llm.py` extracts:

- **Token usage** — `input_tokens` and `output_tokens` from `response.usage_metadata`
- **Latency and stop reason** — from `response.response_metadata`
- **Thinking blocks** — Claude extended thinking returns `content` as a list with `{"type": "thinking", "thinking": "..."}` entries; detected and logged at debug level

This data is emitted as an `llm_invocation_success` structlog event at info level.

## Memory Distribution

| Data | Store | Access Pattern |
|------|-------|---------------|
| Conversation state | DynamoDB (checkpointer) | LangGraph native |
| Cross-session memory | DynamoDB (LangMem) | Namespace + key |
| User accounts | DynamoDB (users) | PK: user_id, GSI: email |
| Conversation costs | DynamoDB (conversation_costs) | PK: session_id, GSI: user_id+created_at, atomic ADD counters |
| Usage summaries | DynamoDB (usage_summary) | PK/SK composite |
| Document embeddings | OpenSearch (k-NN) | Similarity search |
| Temporal facts | Redis sorted sets | ZRANGEBYSCORE |
| Fact audit trail | Redis Streams | Append-only |
| Cache / rate limits | Redis | TTL-based |
| Prompt cache | Redis | TTL 1h, key: `prompt_cache:{provider}:{name}` |
| Evaluation records | DynamoDB (evaluation_records) | PK: evaluation_id, GSIs: session_id, user_id+created_at, created_at |
| Analysis reports | DynamoDB (analysis_reports) | PK: report_id, GSIs: prompt_name+created_at, report_type+created_at |
| Prompt proposals | DynamoDB (prompt_proposals) | PK: proposal_id, GSIs: prompt_name+created_at, review_status+created_at |
| Quality snapshots | Redis sorted sets | key: `quality:{prompt_name}`, score: timestamp |
