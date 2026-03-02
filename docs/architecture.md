# Architecture — Research Analyst Agent

> Render at [https://app.eraser.io](https://app.eraser.io) using diagram-as-code.

```eraser
// Research Analyst Agent — Multi-Agent System Architecture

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
  POST /api/v1/auth/logout
  POST /api/v1/agents/supervisor
  POST /api/v1/agents/brain
  POST /api/v1/agents/voice
  GET /api/v1/agents/active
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

// ── Supervisor Agent ──────────────────────────
Supervisor Agent [shape: rectangle, color: teal, label: "Supervisor (LangGraph StateGraph)"] {
  classify_intent [shape: rounded, label: "classify_intent\n(LLM-powered)"]
  route_after_classify [shape: rounded, label: "route_after_classify"]
  invoke_brain [shape: rounded, label: "invoke_brain"]
  route_after_brain [shape: rounded, label: "route_after_brain"]
  invoke_voice [shape: rounded, label: "invoke_voice"]
  finalize [shape: rounded, label: "finalize"]
}

// ── Brain Agent ("The Brain") ─────────────────
Brain Agent [shape: rectangle, color: blue, label: "Brain Agent (LangGraph StateGraph)"] {
  intake [shape: rounded]
  research [shape: rounded]
  retrieve_context [shape: rounded]
  analyze [shape: rounded, label: "analyze\n(map-reduce\nfor large sets)"]
  format_output [shape: rounded]
  brain_error_handler [shape: rounded, label: "error_handler"]
}

// Source Attribution
Source Attribution [shape: rectangle, color: green, label: "Source Attribution Pipeline"] {
  Doc Headers [shape: rounded, label: "Document Headers\n[Doc N — title\n(relevance: X.XX)]"]
  LLM Sources [shape: rounded, label: "LLM Extracts\nSources from Headers"]
  Fallback Sources [shape: rounded, label: "Fallback:\n_sources_from_context()"]
}

// ── Voice Agent ────────────────────────────────
Voice Agent [shape: rectangle, color: orange, label: "Voice Agent (LangGraph StateGraph)"] {
  prepare_delivery [shape: rounded, label: "prepare_delivery\n(deterministic formatters)"]
  deliver_slack [shape: rounded, label: "deliver_slack\n(fail-open)"]
  deliver_email [shape: rounded, label: "deliver_email\n(fail-open)"]
  confirm_delivery [shape: rounded, label: "confirm_delivery"]
  voice_error_handler [shape: rounded, label: "error_handler"]
}

// MCP Configuration
MCP Config [shape: rectangle, color: purple, label: "MCP Config\n(Settings)"] {
  Slack Config [shape: rounded, label: "slack_mcp_enabled\nslack_bot_token\nslack_default_channel"]
  Email Config [shape: rounded, label: "email_mcp_enabled\nemail_smtp_host\nemail_from_address"]
}

// Brain Tools
search_knowledge_base [shape: diamond, color: purple]
query_temporal_facts [shape: diamond, color: purple]
store_fact [shape: diamond, color: purple]
get_user_context [shape: diamond, color: purple]

// Voice Tools
slack_send_message [shape: diamond, color: orange]
slack_search_messages [shape: diamond, color: orange]
email_send [shape: diamond, color: orange]
email_search_inbox [shape: diamond, color: orange]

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
  agent_execution_logs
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
Slack API [shape: hexagon, color: teal, label: "Slack API\n(slack_sdk)"]
SMTP Server [shape: hexagon, color: teal, label: "SMTP Server\n(aiosmtplib)"]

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

// ── Connections — Request Path ──────────────────
Client -> Middleware
Middleware -> FastAPI
FastAPI -> Supervisor Agent [label: "/agents/supervisor"]
FastAPI -> Brain Agent [label: "/agents/brain (direct)"]
FastAPI -> Voice Agent [label: "/agents/voice (direct)"]

// ── Supervisor Flow ─────────────────────────────
classify_intent -> route_after_classify [label: "JSON intent"]
route_after_classify -> invoke_brain [label: "research_only\nor research_and_delivery"]
route_after_classify -> invoke_voice [label: "delivery_only\n(with destination)"]
route_after_classify -> finalize [label: "clarification_needed"]
invoke_brain -> route_after_brain
route_after_brain -> invoke_voice [label: "intent=\nresearch_and_delivery"]
route_after_brain -> finalize [label: "intent=\nresearch_only\nor error"]
invoke_voice -> finalize
finalize -> Client [label: "SupervisorResponse"]

// Supervisor delegates to sub-agents
classify_intent -> LLM Router [label: "classify query\nintent"]
invoke_brain -> Brain Agent [label: "invoke graph"]
invoke_voice -> Voice Agent [label: "invoke graph\n(extracted_email,\nextracted_slack_channel,\nquery, llm config)"]

// ── Brain Agent Flow ────────────────────────────
intake -> research
research -> retrieve_context
retrieve_context -> analyze
analyze -> Source Attribution
Source Attribution -> format_output [label: "complete"]
analyze -> research [label: "needs_more_info"]
intake -> brain_error_handler [label: "error"]
analyze -> brain_error_handler [label: "error"]

// Brain Tools
retrieve_context -> search_knowledge_base
retrieve_context -> query_temporal_facts
retrieve_context -> get_user_context
analyze -> store_fact

// ── Voice Agent Flow ────────────────────────────
prepare_delivery -> deliver_slack
deliver_slack -> deliver_email
deliver_email -> confirm_delivery
prepare_delivery -> voice_error_handler [label: "error"]

// Voice Tools — config-aware
deliver_slack -> slack_send_message
deliver_email -> email_send
slack_send_message -> MCP Config [label: "check enabled"]
email_send -> MCP Config [label: "check enabled"]
slack_send_message -> Slack API [label: "if configured\n(AsyncWebClient)"]
email_send -> SMTP Server [label: "if configured\n(aiosmtplib)"]

// ── Data Stores ─────────────────────────────────
search_knowledge_base -> OpenSearch
query_temporal_facts -> Redis
store_fact -> Redis
get_user_context -> Redis

// ── LLM Calls ───────────────────────────────────
research -> LLM Router
analyze -> LLM Router
// prepare_delivery uses deterministic formatters (no LLM call)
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

// ── State Persistence ───────────────────────────
Brain Agent -> DynamoDB [label: "checkpoints"]
Supervisor Agent -> DynamoDB [label: "agent_execution_logs"]

// ── Observability ───────────────────────────────
Brain Agent -> LangSmith
Voice Agent -> LangSmith
Brain Agent -> CloudWatch
DeepEval -> Confident AI [label: "push results"]
FastAPI -> OTel Collector [label: "traces + metrics"]
Brain Agent -> OTel Collector [label: "spans"]
Voice Agent -> OTel Collector [label: "spans"]
Redis -> OTel Collector [label: "auto-instrumented"]
OpenSearch -> OTel Collector [label: "auto-instrumented"]
OTel Collector -> Jaeger [label: "traces (OTLP)"]

// ── Self-Improvement Pipeline Connections ────────
Brain Agent -> Evaluator [label: "fire-and-forget\n(sampled)"]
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

## Multi-Agent Architecture

The system uses three LangGraph agents orchestrated by an intelligent Supervisor with LLM-powered intent classification:

### Supervisor Agent

**Responsibility:** Classify user intent via LLM, route between Brain (research) and Voice (delivery) agents, extract delivery details (email addresses, Slack channels) from the query, return clarification responses when delivery info is missing. Track which agents were invoked and why (`routed_agents`, `routing_decision`). Aggregate results and audit logs into a single `SupervisorResponse`.

LLM-powered intent classification routing:

```
Entry -> classify_intent -> route_after_classify -> {
  invoke_brain -> route_after_brain -> {invoke_voice | finalize}
  invoke_voice -> finalize
  finalize (clarification / error)
} -> END
```

- **classify_intent** — uses `invoke_llm_with_fallback` with `CLASSIFY_INTENT_PROMPT` to classify the query into one of: `research_only`, `delivery_only`, `research_and_delivery`, `clarification_needed`; extracts email addresses and Slack channels from the query text
- **route_after_classify** — routes to `invoke_brain` for research intents, `invoke_voice` for delivery-only (when destination is available), or `finalize` for clarification needed
- **invoke_brain** — delegates to the Brain Agent graph, collects `brain_result` and `agent_logs`; records `"brain"` in `routed_agents` and builds `routing_decision`
- **route_after_brain** — routes to `invoke_voice` if `intent=research_and_delivery` and Brain succeeded, otherwise to `finalize`
- **invoke_voice** — delegates to the Voice Agent graph, passes `extracted_email`, `extracted_slack_channel`, full LLM config, and `query`; appends `"voice"` to `routed_agents`
- **finalize** — combines brain and voice results into the final `SupervisorResponse`

#### Intent Classification

The Supervisor classifies every query into one of four intents:

| Intent | Description | Example Query |
|--------|-------------|---------------|
| `research_only` | Research/analysis with no delivery | "What is quantum computing?" |
| `delivery_only` | Deliver a previous result (no new research) | "Send the report to user@example.com" |
| `research_and_delivery` | Research AND deliver results | "Research AI trends and send to #general" |
| `clarification_needed` | Delivery mentioned but no destination provided | "Send the report" (no email/channel) |

#### Routing Transparency

The Supervisor exposes these fields in every response for full decision visibility:

| Field | Type | Description |
|-------|------|-------------|
| `status` | `str` | `"completed"`, `"clarification_needed"`, or `"failed"` |
| `intent` | `str` | The classified intent |
| `clarification_needed` | `str \| null` | Message explaining what info is missing |
| `routed_agents` | `list[str]` | Ordered list of agents invoked (e.g. `["brain", "voice"]` or `["brain"]`) |
| `routing_decision` | `str` | Human-readable explanation of why the supervisor routed the query to each agent |

Example `routing_decision` values:
- `"Intent classified as 'research_and_delivery'. Extracted email: 'user@example.com', Slack channel: '#general'."`
- `"Brain agent completed research successfully. Routing to Voice agent for delivery (intent=research_and_delivery)."`
- `"Brain agent completed research successfully. No delivery requested (intent=research_only)."`

### Brain Agent ("The Brain")

**Responsibility:** Research and analysis engine. Takes a user query and LLM config (`llm_client_type`, `llm_client_model_id`, `llm_client_model_fallback_id`), plans research strategies, retrieves documents and temporal facts, synthesizes analysis with confidence scoring, and produces a structured `AnalysisResult`.

Autonomous research loop:

```
intake -> research -> retrieve_context -> analyze -> format_output -> END
                         ^                    |
                         |   needs_more_info  |
                         +--------------------+
```

- **intake** — validates and extracts the research topic
- **research** — LLM plans search queries, entities, and time ranges (supports Bedrock and Vertex AI with automatic fallback)
- **retrieve_context** — calls 3 tools in parallel: OpenSearch k-NN, Redis sorted sets, user context cache
- **analyze** — synthesizes all context into structured JSON with source attribution; uses map-reduce when documents exceed threshold (>5)
- **format_output** — validates into a typed Pydantic `AnalysisResult`

### Voice Agent

**Responsibility:** Delivery agent. Takes an `AnalysisResult` from the Brain agent, formats it into Slack Block Kit messages and professional HTML emails using deterministic formatters (no LLM call), and delivers via MCP integrations. Fail-open design ensures delivery errors never block the response.

Sequential delivery pipeline (fail-open):

```
prepare_delivery -> deliver_slack -> deliver_email -> confirm_delivery -> END
```

- **prepare_delivery** — uses deterministic formatters (`format_slack_blocks` and `format_email`) to produce Slack Block Kit blocks (header, sections, dividers, context) and professional HTML emails with inline CSS; no LLM call required, making it faster, cheaper, and consistent
- **deliver_slack** — sends via `slack_send_message` tool with Block Kit blocks for rich formatting and plain-text fallback; reads channel from `state.slack_channel` -> `settings.slack_default_channel` -> `"research-updates"` fallback
- **deliver_email** — sends via `email_send` tool; reads recipient from `state.user_email` -> `settings.email_from_address` -> empty fallback
- **confirm_delivery** — logs final delivery status; errors in delivery nodes never block the pipeline

### Conversation Context Flow

The Voice agent receives conversation context and LLM configuration from upstream callers:

| Field | Source (Supervisor) | Source (Direct `/agents/voice`) |
|-------|--------------------|---------------------------------|
| `query` | From `SupervisorState.query` | From `VoiceRequest.query` |
| `llm_client_type` | From `SupervisorState.llm_client_type` | From `VoiceRequest.llm_client_type` |
| `llm_client_model_id` | From `SupervisorState.llm_client_model_id` | From `VoiceRequest.llm_client_model_id` |
| `llm_client_model_fallback_id` | From `SupervisorState.llm_client_model_fallback_id` | From `VoiceRequest.llm_client_model_fallback_id` |
| `user_email` | From `SupervisorState.extracted_email` | From authenticated user's `email` |
| `slack_channel` | From `SupervisorState.extracted_slack_channel` | From `settings.slack_default_channel` |

### MCP Tool Configuration

Voice tools follow a two-tier check pattern before executing real SDK calls:

1. **Enabled check** — `settings.*_mcp_enabled` must be `true`, else returns "not enabled"
2. **Credentials check** — required credentials (bot token / SMTP host) must be set, else returns "not configured"
3. **Real delivery** — `slack_send_message` uses `slack_sdk.AsyncWebClient.chat_postMessage()`; `email_send` uses `aiosmtplib.send()` with TLS

Delivery nodes detect success by checking that the tool result does NOT contain "not enabled", "not configured", or "delivery failed".

| Tool | Config Flag | Required Credential | SDK |
|------|------------|---------------------|-----|
| `slack_send_message` | `SLACK_MCP_ENABLED` | `SLACK_BOT_TOKEN` | `slack_sdk` `AsyncWebClient` |
| `slack_search_messages` | `SLACK_MCP_ENABLED` | `SLACK_BOT_TOKEN` | `slack_sdk` `AsyncWebClient` |
| `email_send` | `EMAIL_MCP_ENABLED` | `EMAIL_SMTP_HOST` | `aiosmtplib` |
| `email_search_inbox` | `EMAIL_MCP_ENABLED` | `EMAIL_SMTP_HOST` | Stub (IMAP not yet supported) |

## Data Flow

1. **Client** authenticates via POST /api/v1/auth/login -> receives JWT tokens
2. **Client** sends POST /api/v1/agents/supervisor with query and `Authorization: Bearer <token>` header (or legacy `X-API-Key`)
3. **Middleware** validates JWT Bearer token or API key (dual auth), applies rate limit, attaches security response headers
4. **FastAPI** creates session, invokes LangGraph Supervisor
5. **Supervisor** classifies intent via `classify_intent` node (LLM-powered): determines `research_only`, `delivery_only`, `research_and_delivery`, or `clarification_needed`; extracts email addresses and Slack channels from the query
6. **Supervisor** invokes Brain Agent (if research intent):
   - **intake** validates and extracts topic
   - **research** uses the LLM router (`invoke_llm_with_fallback`) to plan research strategy; router validates model ID against allowlist, invokes the primary model, and falls back to secondary on failure
   - **retrieve_context** calls 3 tools in parallel:
     - `search_knowledge_base` -> OpenSearch k-NN (returns docs with title, source, relevance score)
     - `query_temporal_facts` -> Redis sorted sets
     - `get_user_context` -> Redis cache
   - **analyze** synthesizes all context via the LLM router:
     - **Map-reduce** (>5 documents): each chunk is summarized in parallel, then summaries are reduced into the final analysis
     - **Single-pass** (<=5 documents): all documents processed in one call
     - **Source attribution**: documents are formatted with `[Document N -- title (relevance: X.XX)]` headers; LLM is instructed to populate `sources` from these headers; `_sources_from_context` fallback guarantees sources are always present
     - May loop back to **research** if `needs_more_info` (max iterations per request, capped at 5)
     - LLM response metadata (token usage, latency, stop reason, thinking blocks) is logged for observability
     - **Cost tracking**: token usage is recorded per-session in DynamoDB via atomic counters
     - **Content safety**: Bedrock Guardrails filter content (hate, violence, PII, prompt attacks); Vertex AI Safety Filters block harmful categories
   - **format_output** validates into typed `AnalysisResult`
6. **Supervisor** records `"brain"` in `routed_agents` and builds `routing_decision` explaining the routing choice; routes based on classified `intent` and Brain status
7. If `intent=research_and_delivery` and Brain succeeded, **Supervisor** invokes Voice Agent with extracted delivery details (`extracted_email`, `extracted_slack_channel`) and full LLM config:
   - **prepare_delivery** formats analysis into Slack Block Kit blocks and professional HTML email using deterministic formatters (no LLM call)
   - **deliver_slack** sends to Slack via `slack_sdk` `AsyncWebClient` (checks `SLACK_MCP_ENABLED` and `SLACK_BOT_TOKEN` first)
   - **deliver_email** sends email via `aiosmtplib` (checks `EMAIL_MCP_ENABLED` and `EMAIL_SMTP_HOST` first)
   - **confirm_delivery** logs final status
   - Supervisor appends `"voice"` to `routed_agents`
8. **Supervisor** finalizes and returns `SupervisorResponse` with `brain_result`, `delivery` status, `status`, `intent`, `clarification_needed`, `routed_agents`, `routing_decision`, and `agent_logs` audit trail
9. **Self-Improvement** (background, sampled): after agent completes, fires evaluation via `asyncio.create_task`:
   - **Evaluator** runs DeepEval metrics (relevancy, faithfulness, hallucination) in a thread pool
   - Persists `EvaluationRecord` to DynamoDB, posts scores as LangSmith feedback
   - **Pattern Detector** (via API) aggregates evaluations over time windows, detects error patterns and quality trends
   - **Proposal Generator** (via API) uses LLM to propose targeted prompt improvements based on analysis reports
   - **Safety Validator** checks proposed prompts through Bedrock Guardrails + Vertex AI Safety Filters
   - **Human Review** (via API) -- proposals require explicit approval before any prompt changes take effect

### API Entry Points

| Endpoint | Description | What it invokes |
|----------|-------------|----------------|
| `POST /api/v1/agents/supervisor` | Full research + delivery flow (LLM-classified intent) | Supervisor -> classify_intent -> Brain -> Voice |
| `POST /api/v1/agents/brain` | Research only (forces `intent=research_only`) | Supervisor (intent overridden to skip delivery) |
| `POST /api/v1/agents/voice` | Direct delivery with provided analysis | Voice agent directly |
| `GET /api/v1/agents/active` | List registered agents with stats | Registry query |

### Source Attribution Pipeline

Retrieved documents carry metadata through the entire RAG pipeline:

1. **retrieve_context** returns documents with `title`, `source`, and `score` metadata
2. **analyze** formats each document with a `[Document N -- title (relevance: X.XX)]` header
3. The LLM prompt instructs the model to populate `sources` from these headers
4. A fallback mechanism (`_sources_from_context`) guarantees sources are always present, even if the LLM omits them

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

1. `SecurityHeadersMiddleware` -- attaches `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, HSTS (production only)
2. `APIKeyMiddleware` -- validates `X-API-Key` header; passes through `Authorization: Bearer` tokens for JWT validation in `Depends(get_current_user)`; disabled when neither `API_KEY` nor `JWT_SECRET_KEY` is set
3. `Depends(get_current_user)` -- FastAPI dependency on protected routes: validates JWT Bearer first, falls back to X-API-Key
4. `@limiter.limit(...)` -- per-endpoint rate limits via slowapi (configurable via `API_RATE_LIMIT_*` env vars)

## Observability Layers

| Layer | Tool | Scope |
|-------|------|-------|
| LLM Tracing | LangSmith | Agent runs, tool calls, token usage, LLM latency |
| LLM Response Logging | structlog | Per-invocation token counts (`input_tokens`, `output_tokens`), latency, stop reason, thinking block detection |
| LLM Evaluation | DeepEval -> Confident AI | Output quality (relevancy, hallucination, faithfulness); results pushed to Confident AI dashboard via `DEEPEVAL_API_KEY` |
| Eval Metadata | DeepEval tests | Each eval captures `input_tokens`, `output_tokens`, `latency_ms`, `stop_reason`, `thinking_text` for debugging |
| Infra Tracing | OpenTelemetry -> Jaeger | HTTP requests, DB queries, distributed traces ([localhost:16686](http://localhost:16686)) |
| Infra Metrics | OpenTelemetry | Four Golden Signals (latency, traffic, errors, saturation) |
| Structured Logging | structlog | JSON logs, correlation IDs, CloudWatch ingestion |
| Log Monitoring | CloudWatch | Metrics from logs, alarms, dashboards |
| Agent Execution Logs | DynamoDB | Per-agent audit trail (duration, tokens, cost, status) |

### LLM Response Logging

After each successful LLM invocation, the `_log_llm_response` helper in `src/integrations/llm.py` extracts:

- **Token usage** -- `input_tokens` and `output_tokens` from `response.usage_metadata`
- **Latency and stop reason** -- from `response.response_metadata`
- **Thinking blocks** -- Claude extended thinking returns `content` as a list with `{"type": "thinking", "thinking": "..."}` entries; detected and logged at debug level

This data is emitted as an `llm_invocation_success` structlog event at info level.

## Memory Architecture

```eraser
// Memory Architecture — Data Stores and Access Patterns

// ── Redis Layer ───────────────────────────────────
Redis [shape: cylinder, color: red, label: "Redis"] {
  facts_sorted_sets [shape: rounded, label: "Sorted Sets\nfacts:{entity}\n(bi-temporal facts)"]
  fact_audit_stream [shape: rounded, label: "Streams\nfact_audit\n(append-only audit)"]
  session_hash [shape: rounded, label: "Hash\nsession:{user_id}\n(auth sessions, TTL)"]
  user_context_kv [shape: rounded, label: "KV\nuser_context:{user_id}\n(cached preferences,\nTTL 3600s)"]
  memory_kv [shape: rounded, label: "KV\nmemory:{user_id}:{ns}:{key}\n(cross-session memory)"]
  prompt_cache_kv [shape: rounded, label: "KV\nprompt_cache:{provider}:{name}\n(prompt cache, TTL 3600s)"]
  quality_sorted_sets [shape: rounded, label: "Sorted Sets\nquality:{prompt_name}\n(quality snapshots)"]
  jwt_blacklist_kv [shape: rounded, label: "KV\njwt_blacklist:{jti}\n(revoked tokens, TTL)"]
}

// ── DynamoDB Layer (11 tables) ────────────────────
DynamoDB [shape: cylinder, color: orange, label: "DynamoDB\n(11 tables)"] {
  agent_sessions [shape: rounded, label: "agent_sessions\n(session metadata\n+ results + routing)"]
  langgraph_checkpoints [shape: rounded, label: "langgraph_checkpoints\n(LangGraph state)"]
  langgraph_checkpoint_writes [shape: rounded, label: "langgraph_checkpoint_writes\n(channel writes)"]
  memory_store [shape: rounded, label: "memory_store\n(cross-session LangMem)"]
  users [shape: rounded, label: "users\n(user accounts)"]
  conversation_costs [shape: rounded, label: "conversation_costs\n(token usage/cost,\natomic ADD)"]
  usage_summary [shape: rounded, label: "usage_summary\n(aggregated stats)"]
  agent_execution_logs [shape: rounded, label: "agent_execution_logs\n(per-agent audit trail)"]
  evaluation_records [shape: rounded, label: "evaluation_records\n(DeepEval metrics)"]
  analysis_reports [shape: rounded, label: "analysis_reports\n(self-improvement\nsummaries)"]
  prompt_proposals [shape: rounded, label: "prompt_proposals\n(LLM-generated\nprompt improvements)"]
}

// ── OpenSearch Layer ──────────────────────────────
OpenSearch [shape: cylinder, color: orange, label: "OpenSearch\nServerless"] {
  knowledge_base [shape: rounded, label: "knowledge_base\nkNN vector search\n(1024 dims, HNSW, L2)"]
}

// ── Components that access stores ─────────────────
Brain Agent [shape: rectangle, color: blue]
Voice Agent [shape: rectangle, color: orange]
Supervisor Agent [shape: rectangle, color: teal]
Auth Middleware [shape: rectangle, color: red]
Prompt Manager [shape: rectangle, color: purple]
Self Improvement [shape: rectangle, color: teal, label: "Self-Improvement\nPipeline"]
Cost Tracker [shape: rectangle, color: yellow]
LangGraph Runtime [shape: rectangle, color: green]

// ── Connections — Brain Agent ─────────────────────
Brain Agent -> facts_sorted_sets [label: "query_temporal_facts\nstore_fact"]
Brain Agent -> fact_audit_stream [label: "store_fact\n(audit)"]
Brain Agent -> user_context_kv [label: "get_user_context"]
Brain Agent -> knowledge_base [label: "search_knowledge_base"]

// ── Connections — Voice Agent ─────────────────────
Voice Agent -> agent_execution_logs [label: "log execution"]

// ── Connections — Supervisor ──────────────────────
Supervisor Agent -> agent_sessions [label: "save metadata\n+ routing"]
Supervisor Agent -> agent_execution_logs [label: "log execution"]

// ── Connections — Auth ────────────────────────────
Auth Middleware -> session_hash [label: "session lookup"]
Auth Middleware -> jwt_blacklist_kv [label: "token revocation"]
Auth Middleware -> users [label: "user lookup"]

// ── Connections — Prompt Manager ──────────────────
Prompt Manager -> prompt_cache_kv [label: "cache prompts"]

// ── Connections — Self-Improvement ────────────────
Self Improvement -> evaluation_records [label: "persist evals"]
Self Improvement -> analysis_reports [label: "persist reports"]
Self Improvement -> prompt_proposals [label: "persist proposals"]
Self Improvement -> quality_sorted_sets [label: "quality snapshots"]

// ── Connections — Cost Tracker ────────────────────
Cost Tracker -> conversation_costs [label: "atomic ADD"]
Cost Tracker -> usage_summary [label: "aggregate"]

// ── Connections — LangGraph Runtime ───────────────
LangGraph Runtime -> langgraph_checkpoints [label: "state persistence"]
LangGraph Runtime -> langgraph_checkpoint_writes [label: "channel writes"]
LangGraph Runtime -> memory_store [label: "cross-session\nmemory"]
LangGraph Runtime -> memory_kv [label: "Redis cache"]
```

## Memory Distribution

| Data | Store | Access Pattern |
|------|-------|---------------|
| Conversation state | DynamoDB (checkpointer) | LangGraph native |
| Cross-session memory | DynamoDB (LangMem) | Namespace + key |
| User accounts | DynamoDB (users) | PK: user_id, GSI: email |
| Conversation costs | DynamoDB (conversation_costs) | PK: session_id, GSI: user_id+created_at, atomic ADD counters |
| Usage summaries | DynamoDB (usage_summary) | PK/SK composite |
| Agent execution logs | DynamoDB (agent_execution_logs) | PK: log_id, GSIs: session_id, agent_name+created_at |
| Document embeddings | OpenSearch (k-NN) | Similarity search |
| Temporal facts | Redis sorted sets | ZRANGEBYSCORE |
| Fact audit trail | Redis Streams | Append-only |
| Cache / rate limits | Redis | TTL-based |
| Prompt cache | Redis | TTL 1h, key: `prompt_cache:{provider}:{name}` |
| Evaluation records | DynamoDB (evaluation_records) | PK: evaluation_id, GSIs: session_id, user_id+created_at, created_at |
| Analysis reports | DynamoDB (analysis_reports) | PK: report_id, GSIs: prompt_name+created_at, report_type+created_at |
| Prompt proposals | DynamoDB (prompt_proposals) | PK: proposal_id, GSIs: prompt_name+created_at, review_status+created_at |
| Quality snapshots | Redis sorted sets | key: `quality:{prompt_name}`, score: timestamp |
