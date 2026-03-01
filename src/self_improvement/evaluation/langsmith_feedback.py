"""Post evaluation scores as feedback to LangSmith traces."""

from __future__ import annotations

from typing import Any

import structlog

from src.config import Settings

logger = structlog.get_logger(__name__)

_FEEDBACK_KEYS = [
    ("relevancy_score", "relevancy"),
    ("faithfulness_score", "faithfulness"),
    ("hallucination_score", "hallucination"),
]


def post_feedback_to_langsmith(
    *,
    session_id: str,
    scores: dict[str, Any],
    settings: Settings,
) -> None:
    """Post evaluation scores as feedback to the LangSmith trace.

    Looks up the most recent run for the session, then creates feedback
    entries for each metric score.
    """
    from langsmith import Client

    client = Client(
        api_key=settings.langsmith_api_key,
        api_url="https://api.smith.langchain.com",
    )

    # Find the run associated with this session
    runs = list(
        client.list_runs(
            project_name=settings.langsmith_project,
            filter=f'has(tags, "{session_id}")',
            limit=1,
        )
    )

    if not runs:
        logger.debug("langsmith_no_run_found", session_id=session_id)
        return

    run_id = runs[0].id

    for score_key, feedback_key in _FEEDBACK_KEYS:
        score = scores.get(score_key)
        if score is not None:
            client.create_feedback(
                run_id=run_id,
                key=feedback_key,
                score=float(score),
                comment=f"Auto-evaluated {feedback_key} score",
            )

    logger.info(
        "langsmith_feedback_posted",
        session_id=session_id,
        run_id=str(run_id),
    )
