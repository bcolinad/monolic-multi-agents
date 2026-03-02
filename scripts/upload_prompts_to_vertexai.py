#!/usr/bin/env python3
"""Upload local prompt templates to Vertex AI Prompt Management and verify them.

Creates or updates prompts in Vertex AI Prompt Management, then retrieves each
one to verify it matches the local content. Uses the ``vertexai.Client`` API
(non-deprecated) for versioned prompt storage.

Requires: google-cloud-aiplatform >= 1.130.0  (install with ``uv sync --extra vertexai``)

Usage:
  uv run python scripts/upload_prompts_to_vertexai.py            # upload + verify all
  uv run python scripts/upload_prompts_to_vertexai.py --verify   # verify only (no upload)
  uv run python scripts/upload_prompts_to_vertexai.py --dry-run  # show what would be uploaded
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Prompt registry — maps prompt name → local content + input vars
# ---------------------------------------------------------------------------
from src.agents.brain.prompts.analyze import ANALYSIS_SYSTEM_PROMPT, ANALYSIS_USER_TEMPLATE
from src.agents.brain.prompts.map_reduce import MAP_SYSTEM_PROMPT, MAP_USER_TEMPLATE
from src.agents.brain.prompts.research import RESEARCH_SYSTEM_PROMPT, RESEARCH_USER_TEMPLATE
from src.agents.supervisor.prompts.classify_intent import CLASSIFY_INTENT_SYSTEM, CLASSIFY_INTENT_USER

PROMPTS: dict[str, dict[str, Any]] = {
    "research_system": {
        "description": "System prompt for the research planning node",
        "content": RESEARCH_SYSTEM_PROMPT,
        "input_variables": [],
    },
    "research_user": {
        "description": "User template for the research planning node",
        "content": RESEARCH_USER_TEMPLATE,
        "input_variables": [
            {"name": "topic", "description": "The research topic"},
            {"name": "feedback_section", "description": "Feedback from previous analysis iteration"},
        ],
    },
    "analysis_system": {
        "description": "System prompt for the analysis/synthesis node",
        "content": ANALYSIS_SYSTEM_PROMPT,
        "input_variables": [],
    },
    "analysis_user": {
        "description": "User template for the analysis/synthesis node",
        "content": ANALYSIS_USER_TEMPLATE,
        "input_variables": [
            {"name": "topic", "description": "The research topic"},
            {"name": "context", "description": "Retrieved context from knowledge base and tools"},
        ],
    },
    "map_system": {
        "description": "System prompt for the map-reduce chunk summarization phase",
        "content": MAP_SYSTEM_PROMPT,
        "input_variables": [],
    },
    "map_user": {
        "description": "User template for the map-reduce chunk summarization phase",
        "content": MAP_USER_TEMPLATE,
        "input_variables": [
            {"name": "topic", "description": "The research topic"},
            {"name": "chunk", "description": "A single document chunk to summarize"},
        ],
    },
    "classify_intent_system": {
        "description": "System prompt for supervisor intent classification",
        "content": CLASSIFY_INTENT_SYSTEM,
        "input_variables": [],
    },
    "classify_intent_user": {
        "description": "User template for supervisor intent classification",
        "content": CLASSIFY_INTENT_USER,
        "input_variables": [
            {"name": "query", "description": "The user query to classify"},
        ],
    },
}

# Default model for Vertex AI prompt variants
_DEFAULT_MODEL = "gemini-2.0-flash"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _create_client() -> Any:
    """Create a Vertex AI Client with project credentials from app settings.

    Returns the ``vertexai.Client`` instance.
    """
    from src.config import get_settings

    settings = get_settings()

    # Set credentials file if it exists
    cred_path = Path(settings.google_credentials_file)
    if not cred_path.is_absolute():
        cred_path = Path.cwd() / cred_path
    if cred_path.exists():
        os.environ.setdefault("GOOGLE_APPLICATION_CREDENTIALS", str(cred_path))

    try:
        import vertexai
    except ImportError:
        print("  FAIL — vertexai module not available.")
        print("  Fix: uv sync --extra vertexai")
        sys.exit(1)

    client = vertexai.Client(
        project=settings.google_project or None,
        location=settings.google_location or None,
    )

    # Validate prompt management is available
    if not hasattr(client, "prompts") or not hasattr(client.prompts, "create"):
        print("  FAIL — vertexai.Client is missing prompt management methods.")
        print("  Your google-cloud-aiplatform version is too old.")
        print("  Fix: uv sync --extra vertexai  (requires google-cloud-aiplatform >= 1.130.0)")
        sys.exit(1)

    return client


def _build_prompt_id_cache(client: Any) -> dict[str, dict[str, str]]:
    """Build a cache mapping prompt display_name → {id} from Vertex AI.

    Lists all prompts in the project, then fetches each to read its
    ``dataset.display_name`` attribute.

    Returns dict like: ``{"research_system": {"id": "123456"}}``
    """
    cache: dict[str, dict[str, str]] = {}
    try:
        for ref in client.prompts.list():
            prompt_id: str = getattr(ref, "prompt_id", "") or ""
            if not prompt_id:
                continue
            try:
                prompt_obj = client.prompts.get(prompt_id=prompt_id)
                dataset = getattr(prompt_obj, "dataset", None)
                name: str = ""
                if dataset:
                    name = getattr(dataset, "display_name", "") or ""
                if name:
                    cache[name] = {"id": prompt_id}
            except Exception as inner_exc:
                print(f"  WARNING: Could not read prompt {prompt_id}: {inner_exc}")
    except Exception as exc:
        print(f"  WARNING: Could not list prompts: {exc}")
    return cache


def _get_prompt_id_by_name(
    client: Any,
    name: str,
    cache: dict[str, dict[str, str]],
) -> str | None:
    """Look up a prompt's ID by its display name using the cache.

    Falls back to a fresh list if not in cache.
    """
    if name in cache:
        return cache[name]["id"]

    # Cache miss — try refreshing
    try:
        for ref in client.prompts.list():
            prompt_id: str = getattr(ref, "prompt_id", "") or ""
            if not prompt_id:
                continue
            try:
                prompt_obj = client.prompts.get(prompt_id=prompt_id)
                dataset = getattr(prompt_obj, "dataset", None)
                found_name: str = ""
                if dataset:
                    found_name = getattr(dataset, "display_name", "") or ""
                if found_name == name:
                    cache[name] = {"id": prompt_id}
                    return prompt_id
            except Exception as inner_exc:
                print(f"  WARNING: Could not read prompt {prompt_id}: {inner_exc}")
    except Exception as exc:
        print(f"  WARNING: Could not refresh prompt list: {exc}")
    return None


def _build_prompt_dict(name: str, prompt_def: dict[str, Any]) -> dict[str, Any]:
    """Build a Vertex AI Prompt dict from a local prompt definition.

    Uses the ``vertexai.types`` structured format:
    - ``prompt_data.contents`` for the prompt text
    - ``prompt_data.model`` for the model
    - ``prompt_data.variables`` for input variables
    """
    from google.genai import types as genai_types

    # Build the prompt content as a user message
    content = genai_types.Content(
        role="user",
        parts=[genai_types.Part(text=prompt_def["content"])],
    )

    # Build variable placeholders
    variables: list[dict[str, Any]] | None = None
    if prompt_def["input_variables"]:
        variables = [
            {v["name"]: genai_types.Part(text=f"<{v['description']}>")} for v in prompt_def["input_variables"]
        ]

    prompt_data: dict[str, Any] = {
        "contents": [content],
        "model": _DEFAULT_MODEL,
    }
    if variables:
        prompt_data["variables"] = variables

    return {"prompt_data": prompt_data}


def _normalize_whitespace(text: str) -> str:
    """Normalize whitespace for comparison (collapse runs of whitespace)."""
    return " ".join(text.split())


def _extract_text_from_prompt(prompt_obj: Any) -> str:
    """Extract the text content from a retrieved Vertex AI Prompt object."""
    prompt_data = getattr(prompt_obj, "prompt_data", None)
    if prompt_data is None:
        return ""

    # Try contents list first (new API stores text in Content objects)
    contents = getattr(prompt_data, "contents", None)
    if contents:
        texts: list[str] = []
        for content_item in contents:
            parts = getattr(content_item, "parts", [])
            for part in parts:
                text = getattr(part, "text", None)
                if text:
                    texts.append(text)
        if texts:
            return " ".join(texts)

    # Try system_instruction
    sys_instr = getattr(prompt_data, "system_instruction", None)
    if sys_instr:
        parts = getattr(sys_instr, "parts", [])
        texts = [getattr(p, "text", "") for p in parts if getattr(p, "text", None)]
        if texts:
            return " ".join(texts)

    return str(prompt_data)


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------


def upload_prompt(
    client: Any,
    name: str,
    prompt_def: dict[str, Any],
    cache: dict[str, dict[str, str]],
    *,
    dry_run: bool = False,
) -> bool:
    """Upload or update a single prompt in Vertex AI Prompt Management.

    Creates a new prompt or a new version of an existing prompt.

    Returns True on success, False on failure.
    """
    content_preview = textwrap.shorten(prompt_def["content"], width=80, placeholder="...")
    existing_id = _get_prompt_id_by_name(client, name, cache)

    if dry_run:
        action = "NEW VERSION" if existing_id else "CREATE"
        print(f"  [DRY RUN] Would {action}: {name}")
        print(f"    Description: {prompt_def['description']}")
        print(f"    Content: {content_preview}")
        if existing_id:
            print(f"    Prompt ID: {existing_id}")
        if prompt_def["input_variables"]:
            var_names = [v["name"] for v in prompt_def["input_variables"]]
            print(f"    Variables: {var_names}")
        return True

    try:
        from vertexai import types

        prompt_dict = _build_prompt_dict(name, prompt_def)

        if existing_id:
            # Create a new version of an existing prompt
            result = client.prompts.create_version(
                prompt_id=existing_id,
                prompt=prompt_dict,
            )
            version_id = getattr(result, "version_id", "latest")
            print(f"  NEW VERSION: {name} (id: {existing_id}, version: {version_id})")
        else:
            # Create a brand new prompt
            config = types.CreatePromptConfig(prompt_display_name=name)
            result = client.prompts.create(prompt=prompt_dict, config=config)
            new_id = getattr(result, "prompt_id", "unknown")
            cache[name] = {"id": str(new_id)}
            print(f"  CREATED: {name} (id: {new_id})")
        return True
    except Exception as exc:
        print(f"  FAIL — {name}: {type(exc).__name__}: {exc}")
        return False


# ---------------------------------------------------------------------------
# Verify
# ---------------------------------------------------------------------------


def verify_prompt(
    client: Any,
    name: str,
    prompt_def: dict[str, Any],
    cache: dict[str, dict[str, str]],
) -> bool:
    """Verify a prompt exists in Vertex AI and matches local content.

    Returns True if verified, False if mismatch or missing.
    """
    prompt_id = _get_prompt_id_by_name(client, name, cache)
    if not prompt_id:
        print(f"  MISSING: {name} — not found in Vertex AI")
        return False

    try:
        prompt_obj = client.prompts.get(prompt_id=prompt_id)
    except Exception as exc:
        print(f"  ERROR: {name} (id: {prompt_id}) — {type(exc).__name__}: {exc}")
        return False

    remote_text = _extract_text_from_prompt(prompt_obj)

    local_normalized = _normalize_whitespace(prompt_def["content"])
    remote_normalized = _normalize_whitespace(remote_text)

    if local_normalized == remote_normalized:
        print(f"  OK: {name} (id: {prompt_id}) — content matches")
        return True

    print(f"  MISMATCH: {name} (id: {prompt_id}) — content differs")
    local_preview = textwrap.shorten(prompt_def["content"], width=60, placeholder="...")
    remote_preview = textwrap.shorten(remote_text, width=60, placeholder="...")
    print(f"    Local:  {local_preview}")
    print(f"    Remote: {remote_preview}")
    return False


# ---------------------------------------------------------------------------
# Export prompt ID mapping (for use by agent code)
# ---------------------------------------------------------------------------


def export_prompt_id_mapping(cache: dict[str, dict[str, str]]) -> None:
    """Print the prompt name → ID mapping for use in agent configuration."""
    print()
    print("-" * 60)
    print("  Prompt ID Mapping (use these in your agent config)")
    print("-" * 60)
    for name in PROMPTS:
        if name in cache:
            print(f"  {name}: {cache[name]['id']}")
        else:
            print(f"  {name}: NOT FOUND")
    print()
    print("  Add these to your .env or settings:")
    print()
    for name in PROMPTS:
        if name in cache:
            env_key = f"VERTEXAI_PROMPT_ID_{name.upper()}"
            print(f"  {env_key}={cache[name]['id']}")
    print("-" * 60)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Upload local prompts to Vertex AI Prompt Management and verify them."
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify only — do not upload, just check remote matches local.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be uploaded without making changes.",
    )
    parser.add_argument(
        "--export-ids",
        action="store_true",
        help="Print prompt name → ID mapping after upload/verify.",
    )
    args = parser.parse_args()

    from src.config import get_settings

    settings = get_settings()

    print("=" * 60)
    print("  Vertex AI Prompt Management — Upload & Verify")
    print("=" * 60)
    print(f"  GOOGLE_PROJECT  : {settings.google_project or '(not set)'}")
    print(f"  GOOGLE_LOCATION : {settings.google_location}")
    print(f"  CREDENTIALS     : {settings.google_credentials_file}")
    print(f"  Prompts         : {len(PROMPTS)}")
    print(
        f"  Mode            : "
        f"{'verify-only' if args.verify else ('dry-run' if args.dry_run else 'upload + verify')}"
    )
    print()

    # Initialize Vertex AI Client
    print("[0] Initializing Vertex AI Client ...")
    client = _create_client()
    print("  OK — Client initialized")
    print()

    # Build ID cache upfront
    print("[1] Building prompt ID cache ...")
    cache = _build_prompt_id_cache(client)
    cached_names = [n for n in PROMPTS if n in cache]
    print(f"  Found {len(cached_names)} existing prompt(s): {cached_names}")
    print()

    success_count = 0
    fail_count = 0

    if not args.verify:
        print("[2] Uploading prompts ...")
        for name, prompt_def in PROMPTS.items():
            ok = upload_prompt(client, name, prompt_def, cache, dry_run=args.dry_run)
            if ok:
                success_count += 1
            else:
                fail_count += 1
        print()

    if not args.dry_run:
        step = "[3]" if not args.verify else "[2]"
        print(f"{step} Verifying prompts ...")
        verify_ok = 0
        verify_fail = 0
        for name, prompt_def in PROMPTS.items():
            ok = verify_prompt(client, name, prompt_def, cache)
            if ok:
                verify_ok += 1
            else:
                verify_fail += 1
        print()
        print(f"  Verification: {verify_ok} OK, {verify_fail} failed")
        if verify_fail > 0:
            fail_count += verify_fail

    # Export IDs if requested, or after successful upload
    if args.export_ids or (not args.verify and not args.dry_run):
        export_prompt_id_mapping(cache)

    print()
    print("=" * 60)
    if fail_count > 0:
        print(f"  DONE — {fail_count} issue(s) found.")
        sys.exit(1)
    else:
        total = success_count if not args.verify else len(PROMPTS)
        print(f"  DONE — {total} prompt(s) OK.")


if __name__ == "__main__":
    main()
