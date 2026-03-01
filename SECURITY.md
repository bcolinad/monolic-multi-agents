# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| main    | Yes       |

## Reporting a Vulnerability

**Do NOT open a public issue for security vulnerabilities.**

Please report security issues by emailing the maintainers directly. Include:

1. Description of the vulnerability
2. Steps to reproduce
3. Potential impact
4. Suggested fix (if any)

We will acknowledge receipt within 48 hours and aim to provide a fix or mitigation within 7 days for critical issues.

## AI / LLM Security Considerations

This project uses LLM-based agents. The following risks are actively mitigated:

### Prompt Injection

- System prompts are managed as code in `src/agent/prompts/` — not user-editable at runtime.
- User input is passed through structured state, never concatenated directly into system prompts.
- Output is validated against typed Pydantic schemas (`AnalysisResult`).

### Data Exfiltration

- Agent tools have scoped access: read from OpenSearch and Redis, write only to Redis Streams.
- No tool has internet access or arbitrary code execution capability.
- MCP delivery (Email, Slack) sends only the final `AnalysisResult`, not raw context.

### Output Validation

- All LLM output is parsed as JSON and validated against `AnalysisResult` schema.
- Malformed output falls back to `raw_response` and is flagged in logs.

## Infrastructure Security

- **IAM**: Least-privilege roles for Bedrock, DynamoDB, OpenSearch, and SSM.
- **Secrets**: Managed via AWS Secrets Manager / SSM Parameter Store. Never in code or env files.
- **Docker**: Non-root user, multi-stage builds, minimal base image.
- **CI/CD**: GitHub Actions pinned to SHA. No `[skip ci]` on main.
- **Dependencies**: Dependabot enabled for weekly updates. `uv.lock` committed for reproducibility.

## Observability and Audit

- All agent runs are traced in LangSmith (tool calls, token usage, latency).
- Fact mutations are recorded in Redis Streams as an append-only audit trail.
- API access is logged with `request_id`, `user_id`, and `session_id` via structlog.
- Sensitive data (tokens, embeddings, raw user data) is never logged.
