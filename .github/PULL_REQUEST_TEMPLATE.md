## Summary

<!-- Brief description of what this PR does and why -->

## Changes

-

## Related Issues

<!-- Link related issues: Closes #123, Fixes #456 -->

## Checklist

- [ ] Read the relevant `.agents/skills/` before writing code
- [ ] Tests added/updated — `make test` passes with >= 85% coverage
- [ ] `make lint` passes clean (ruff + mypy)
- [ ] No secrets, tokens, or credentials in committed files
- [ ] Async-first: all I/O functions use `async def`
- [ ] Pydantic v2 API only (`model_validate`, `model_dump`)
- [ ] Logging via `structlog` only (no `print()`, no `logging.getLogger()`)
- [ ] LangChain imports from modern packages (`langchain_core`, `langchain_aws`, `langchain_community`)
- [ ] DB schema change? Created Alembic migration + updated `docs/db-schema.dbml`
- [ ] Architecture change? Updated `docs/architecture.md`
- [ ] API change? Updated Swagger docs (summary, description, response_model, examples)
- [ ] README updated if setup steps, env vars, or features changed
