# Python Clean Code Patterns

Clean code is code that is easy to read, easy to change, and hard to misuse. These patterns apply to every Python file in the project.

## 1. Module Structure

Every Python file follows this exact order:

```python
"""Module docstring — one sentence describing the module purpose."""

from __future__ import annotations

# 1. Standard library imports
import json
import time
from datetime import datetime
from typing import Any

# 2. Third-party imports
import structlog
from fastapi import APIRouter
from pydantic import BaseModel, Field

# 3. Local/first-party imports
from src.config import get_settings
from src.core.exceptions import ResearchError

# 4. Module-level constants and logger
logger = structlog.get_logger(__name__)
MAX_RETRIES = 3

# 5. Public classes and functions
# 6. Private helper classes and functions
```

## 2. Import Discipline

### All imports at module top level — no exceptions

```python
# CORRECT — import at top of file
import json
from src.integrations.redis import get_redis_client

async def store_fact(entity: str, value: str) -> dict[str, Any]:
    """Store a fact in Redis."""
    client = get_redis_client()
    await client.zadd(key, {json.dumps(data): score})
```

```python
# WRONG — import inside function
async def store_fact(entity: str, value: str) -> dict[str, Any]:
    """Store a fact in Redis."""
    from src.integrations.redis import get_redis_client  # NEVER DO THIS
    import json  # NEVER DO THIS
    client = get_redis_client()
```

### Why no deferred imports?

- Makes dependencies visible at a glance.
- Tools like ruff, mypy, and IDEs rely on top-level imports for analysis.
- If you have circular imports, it means your module boundaries are wrong — fix the design.
- Python caches imports after the first load, so "performance" is not a valid reason.

### Resolving circular imports

If module A imports from module B and B imports from A:

1. **Extract shared types** into a `types.py` or `protocols.py` module that both can import from.
2. **Use dependency injection** — pass the dependency as a function argument instead of importing it.
3. **Use `TYPE_CHECKING`** for type-annotation-only imports:

```python
from __future__ import annotations
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.agent.state import AgentState  # only used in type hints
```

## 3. Function Design

### One function, one job

```python
# CORRECT — each function does one thing
async def fetch_facts(entity: str, time_range: tuple[float, float]) -> list[dict]:
    """Fetch temporal facts from Redis."""
    ...

def parse_facts(raw_facts: list[tuple[str, float]]) -> list[dict]:
    """Parse raw Redis results into structured fact dicts."""
    ...

# WRONG — mixing fetch + parse + log in one function
async def get_and_process_facts(entity: str) -> list[dict]:
    """Does everything in 80 lines."""
    ...
```

### Keep functions short

- Target: **15-30 lines** of logic (excluding docstring).
- Hard limit: **50 lines**. If longer, extract helpers.
- A function that fits on one screen is easy to understand.

### Pure functions where possible

Prefer functions that take inputs and return outputs without side effects:

```python
# CORRECT — pure function, easy to test
def build_fact_data(entity: str, attribute: str, value: str, timestamp: float) -> dict[str, Any]:
    """Build a structured fact dict with bi-temporal metadata."""
    return {
        "entity": entity,
        "attribute": attribute,
        "value": value,
        "valid_from": timestamp,
        "recorded_at": time.time(),
    }

# Then use it in the I/O function
async def store_fact(entity: str, attribute: str, value: str) -> None:
    """Store fact to Redis."""
    data = build_fact_data(entity, attribute, value, time.time())
    await redis_client.zadd(key, {json.dumps(data): data["valid_from"]})
```

## 4. Docstrings

### Google style, always

```python
async def search_knowledge_base(query: str, top_k: int = 5) -> list[dict[str, Any]]:
    """Search the knowledge base for documents relevant to the query.

    Performs semantic similarity search over embedded documents in OpenSearch.
    Returns top-k relevant chunks with content, metadata, and relevance scores.

    Args:
        query: The search query text.
        top_k: Number of top results to return.

    Returns:
        List of dicts with keys: content, metadata, score.

    Raises:
        ResearchError: If OpenSearch is unreachable after 3 retries.
    """
```

### When to include each section

| Section | Required when |
|---------|--------------|
| Summary | Always |
| Extended description | Multi-step logic or non-obvious behavior |
| Args | Function takes parameters |
| Returns | Function returns a value (not None) |
| Raises | Function can raise exceptions |

### Private functions — one-liner is fine

```python
def _normalize_score(score: float) -> float:
    """Normalize score to 0.0-1.0 range."""
    return max(0.0, min(1.0, score))
```

## 5. Naming

| What | Convention | Example |
|------|-----------|---------|
| Files | `snake_case.py` | `search_knowledge_base.py` |
| Functions | `snake_case` | `get_user_context()` |
| Variables | `snake_case` | `fact_data` |
| Classes | `PascalCase` | `AnalysisResult` |
| Constants | `SCREAMING_SNAKE` | `MAX_RETRIES` |
| Private | `_prefix` | `_parse_response()` |
| Type aliases | `PascalCase` | `FactChain = list[dict[str, Any]]` |

### Naming rules

- Names should be **descriptive, not abbreviated**: `get_user_context` not `get_usr_ctx`.
- Boolean variables/functions: use `is_`, `has_`, `can_`, `should_` prefixes.
- Functions that return a value: noun or `get_*` prefix.
- Functions that perform an action: verb prefix (`store_fact`, `send_email`).
- Avoid generic names: `data`, `result`, `info`, `temp` — be specific.

## 6. Error Handling

```python
# CORRECT — specific exception, with context
try:
    results = await vector_store.asimilarity_search(query, k=top_k)
except ConnectionError as exc:
    raise ResearchError(
        message="Knowledge base unreachable",
        code="OPENSEARCH_CONNECTION_ERROR",
        detail={"query": query[:100]},
    ) from exc

# WRONG — bare except, swallows everything
try:
    results = await vector_store.asimilarity_search(query)
except:
    return []
```

## 7. Testing Implications

Clean code is testable code:

- **Top-level imports** mean you can mock at module level: `patch("src.integrations.redis.get_redis_client")`.
- **Small functions** are easy to test in isolation.
- **Pure functions** need no mocking at all.
- **Dependency injection** via function arguments makes tests trivial.

## 8. Checklist Before Every Commit

- [ ] All imports at module top level
- [ ] No duplicate imports
- [ ] Every public function has a Google-style docstring
- [ ] No function exceeds 50 lines
- [ ] No bare `except:` or `except Exception: pass`
- [ ] No `print()` statements
- [ ] No commented-out code
- [ ] `ruff check` passes
- [ ] `ruff format` passes
