---
description: Maps code areas to their governing skill. MUST read the skill BEFORE writing or modifying code in that area.
globs:
  - "src/**/*.py"
  - "tests/**/*.py"
  - "docker/**/*"
  - ".github/**/*"
---

# Skill Enforcement

Before writing or modifying ANY code, read the relevant skill(s) from `.agents/skills/` and follow them exactly.

## Area → Skill Mapping

| Area / Files | Skill(s) to Read |
|---|---|
| `src/**/*.py` (general) | `python-code-style`, `python-clean-code` |
| `src/agent/nodes/**` | `prompt-engineering-patterns`, `async-python-patterns` |
| `src/agent/prompts/**` | `prompt-engineering-patterns` |
| `src/agent/graph.py`, `src/agent/state.py` | `python-design-patterns` |
| `src/agent/tools/**` | `python-resilience`, `python-error-handling` |
| `src/api/**` | `async-python-patterns`, `pydantic` |
| `src/config.py` | `python-configuration`, `pydantic` |
| `src/core/types.py`, `src/core/exceptions.py` | `pydantic`, `python-error-handling` |
| `src/integrations/**` | `python-resilience`, `python-resource-management` |
| `src/memory/**` | `python-resource-management`, `async-python-patterns` |
| `src/observability/**` | `python-observability` |
| `tests/**` | `python-testing-patterns` |
| `docker/**`, `docker-compose.yml` | `docker-expert` |
| `.github/workflows/**` | `github-actions-templates` |
| `pyproject.toml`, `uv.lock` | `uv-package-manager` |
| `scripts/upload_prompts_*.py` | See `.claude/rules/03-prompt-upload-sync.md` |
| Project structure changes | `python-project-structure` |

## How to Use

1. Identify which files you are about to touch
2. Look up the skill(s) in the table above
3. Read the skill's `SKILL.md` (and relevant references if needed)
4. Follow the patterns and conventions defined in the skill
5. If a skill conflicts with `CLAUDE.md`, `CLAUDE.md` takes precedence

## Skill Caching — Avoid Redundant Reads

To minimize token usage, do NOT re-read a skill that has already been loaded in the current session:

- **First access:** Read the skill's `SKILL.md` and reference files as normal.
- **Subsequent access (same session):** If the skill content is already in context/memory, use what you already have. Do NOT read the same skill files again.
- **When in doubt:** Check whether the skill content is already present in your conversation context before issuing a Read tool call.

This applies to all skills under `.agents/skills/` — including OWASP references, testing patterns, code style guides, and any other skill files.
