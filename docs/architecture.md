# Architecture — Research Analyst Agent

> Render at [https://app.eraser.io](https://app.eraser.io) using diagram-as-code.

```eraser
// Research Analyst Agent — System Architecture

Client [shape: user]

FastAPI [shape: rectangle, color: green] {
  POST /api/v1/research
  GET /health
}

Research Agent [shape: rectangle, color: blue, label: "The Brain (LangGraph StateGraph)"] {
  intake [shape: rounded]
  research [shape: rounded]
  retrieve_context [shape: rounded]
  analyze [shape: rounded]
  format_output [shape: rounded]
  deliver [shape: rounded]
  error_handler [shape: rounded]
}

// Tools
search_knowledge_base [shape: diamond, color: purple]
query_temporal_facts [shape: diamond, color: purple]
store_fact [shape: diamond, color: purple]
get_user_context [shape: diamond, color: purple]

// External Services
AWS Bedrock [shape: cloud, label: "Claude Sonnet 4\n(ChatBedrock)"]
Titan Embeddings [shape: cloud, label: "Titan Embed v2\n(BedrockEmbeddings)"]

// Data Stores
DynamoDB [shape: cylinder, color: orange] {
  agent_sessions
  langgraph_checkpoints
  langgraph_checkpoint_writes
  memory_store
}
OpenSearch [shape: cylinder, color: orange, label: "OpenSearch\nServerless (k-NN)"]
Redis [shape: cylinder, color: red] {
  sorted_sets [label: "Sorted Sets\n(Temporal Facts)"]
  streams [label: "Streams\n(Audit Trail)"]
  cache [label: "Cache\n(TTL)"]
}

// Delivery
Email MCP [shape: hexagon, color: teal]
Slack MCP [shape: hexagon, color: teal]

// Observability
LangSmith [shape: rectangle, color: gray, label: "LangSmith\n(LLM Tracing)"]
DeepEval [shape: rectangle, color: gray, label: "DeepEval\n(Evaluation)"]
CloudWatch [shape: rectangle, color: gray, label: "CloudWatch\n(Monitoring)"]
OTel Collector [shape: rectangle, color: gray, label: "OTel Collector\n(Infra Tracing + Metrics)"]
Jaeger [shape: rectangle, color: gray, label: "Jaeger\n(Trace UI)"]

// Connections
Client -> FastAPI
FastAPI -> Research Agent

intake -> research
research -> retrieve_context
retrieve_context -> analyze
analyze -> format_output [label: "complete"]
analyze -> research [label: "needs_more_info"]
format_output -> deliver
deliver -> Client [label: "AnalysisResult"]
intake -> error_handler [label: "error"]
analyze -> error_handler [label: "error"]

retrieve_context -> search_knowledge_base
retrieve_context -> query_temporal_facts
retrieve_context -> get_user_context
analyze -> store_fact

search_knowledge_base -> OpenSearch
query_temporal_facts -> Redis
store_fact -> Redis
get_user_context -> Redis

research -> AWS Bedrock
analyze -> AWS Bedrock
search_knowledge_base -> Titan Embeddings

Research Agent -> DynamoDB [label: "checkpoints"]
deliver -> Email MCP
deliver -> Slack MCP

Research Agent -> LangSmith
Research Agent -> CloudWatch
Research Agent -> DeepEval
FastAPI -> OTel Collector [label: "traces + metrics"]
Research Agent -> OTel Collector [label: "spans"]
Redis -> OTel Collector [label: "auto-instrumented"]
OpenSearch -> OTel Collector [label: "auto-instrumented"]
OTel Collector -> Jaeger [label: "traces (OTLP)"]
```

## Data Flow

1. **Client** sends POST /api/v1/research with query
2. **FastAPI** creates session, invokes LangGraph
3. **intake** validates and extracts topic
4. **research** uses Claude Sonnet 4 (Bedrock) to plan research strategy
5. **retrieve_context** calls 3 tools in parallel:
   - `search_knowledge_base` → OpenSearch k-NN
   - `query_temporal_facts` → Redis sorted sets
   - `get_user_context` → Redis cache
6. **analyze** synthesizes all context via Claude Sonnet 4
   - May loop back to **research** if `needs_more_info` (max 3 iterations)
7. **format_output** validates into typed `AnalysisResult`
8. **deliver** sends via Email MCP + Slack MCP (fail-open)
9. Response returned to client

## Observability Layers

| Layer | Tool | Scope |
|-------|------|-------|
| LLM Tracing | LangSmith | Agent runs, tool calls, token usage, LLM latency |
| LLM Evaluation | DeepEval | Output quality (relevancy, hallucination, faithfulness) |
| Infra Tracing | OpenTelemetry → Jaeger | HTTP requests, DB queries, distributed traces ([localhost:16686](http://localhost:16686)) |
| Infra Metrics | OpenTelemetry | Four Golden Signals (latency, traffic, errors, saturation) |
| Structured Logging | structlog | JSON logs, correlation IDs, CloudWatch ingestion |
| Log Monitoring | CloudWatch | Metrics from logs, alarms, dashboards |

## Memory Distribution

| Data | Store | Access Pattern |
|------|-------|---------------|
| Conversation state | DynamoDB (checkpointer) | LangGraph native |
| Cross-session memory | DynamoDB (LangMem) | Namespace + key |
| Document embeddings | OpenSearch (k-NN) | Similarity search |
| Temporal facts | Redis sorted sets | ZRANGEBYSCORE |
| Fact audit trail | Redis Streams | Append-only |
| Cache / rate limits | Redis | TTL-based |
