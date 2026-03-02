#!/usr/bin/env python3
"""Upload local prompt templates to AWS Bedrock Prompt Management and verify them.

Creates or updates prompts in Bedrock Prompt Management, then retrieves each
one to verify it matches the local content.

Usage:
  uv run python scripts/upload_prompts_to_bedrock.py            # upload + verify all
  uv run python scripts/upload_prompts_to_bedrock.py --verify   # verify only (no upload)
  uv run python scripts/upload_prompts_to_bedrock.py --dry-run  # show what would be uploaded
"""

from __future__ import annotations

import argparse
import sys
import textwrap
from typing import Any

import boto3
from botocore.exceptions import ClientError

# ---------------------------------------------------------------------------
# Prompt registry — maps Bedrock prompt name → local content + input vars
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


# ---------------------------------------------------------------------------
# Prompt ID Cache — maps prompt name → Bedrock prompt ID
# ---------------------------------------------------------------------------
_prompt_id_cache: dict[str, str] = {}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_bedrock_agent_client() -> Any:
    """Create a bedrock-agent boto3 client from app settings."""
    from src.config import get_settings

    settings = get_settings()
    kwargs: dict[str, str] = {"region_name": settings.aws_region}
    if settings.aws_endpoint_url:
        kwargs["endpoint_url"] = settings.aws_endpoint_url
    return boto3.client("bedrock-agent", **kwargs)


def _build_prompt_id_cache(client: Any) -> dict[str, dict[str, str]]:
    """Build a cache mapping prompt name → {id, arn} from Bedrock.

    Returns dict like: {"research_system": {"id": "ABC123", "arn": "arn:aws:..."}}
    """
    cache: dict[str, dict[str, str]] = {}
    try:
        paginator = client.get_paginator("list_prompts")
        for page in paginator.paginate():
            for summary in page.get("promptSummaries", []):
                name = summary.get("name")
                prompt_id = summary.get("id")
                prompt_arn = summary.get("arn", "")
                if name and prompt_id:
                    cache[name] = {"id": prompt_id, "arn": prompt_arn}
    except ClientError as exc:
        print(f"  WARNING: Could not list prompts: {exc.response['Error']['Message']}")
    return cache


def _get_prompt_id_by_name(client: Any, name: str, cache: dict[str, dict[str, str]]) -> str | None:
    """Look up a prompt's ID by its name using the cache.

    Falls back to a fresh list if not in cache.
    """
    if name in cache:
        return cache[name]["id"]

    # Cache miss — try refreshing
    try:
        paginator = client.get_paginator("list_prompts")
        for page in paginator.paginate():
            for summary in page.get("promptSummaries", []):
                if summary.get("name") == name:
                    prompt_id = summary["id"]
                    cache[name] = {"id": prompt_id, "arn": summary.get("arn", "")}
                    return prompt_id
    except ClientError:
        pass
    return None


def _find_existing_prompt(
    client: Any, name: str, cache: dict[str, dict[str, str]]
) -> dict[str, Any] | None:
    """Search for an existing prompt by name. Returns summary dict or None."""
    prompt_id = _get_prompt_id_by_name(client, name, cache)
    if prompt_id:
        try:
            resp = client.get_prompt(promptIdentifier=prompt_id)
            return resp
        except ClientError:
            pass
    return None


def _build_variant(prompt_def: dict[str, Any]) -> dict[str, Any]:
    """Build a Bedrock prompt variant from a local prompt definition."""
    template_config: dict[str, Any] = {
        "text": {
            "text": prompt_def["content"],
        }
    }

    if prompt_def["input_variables"]:
        template_config["text"]["inputVariables"] = [
            {"name": v["name"]} for v in prompt_def["input_variables"]
        ]

    return {
        "name": "default",
        "modelId": "anthropic.claude-sonnet-4-20250514-v1:0",
        "templateType": "TEXT",
        "templateConfiguration": template_config,
    }


def _normalize_whitespace(text: str) -> str:
    """Normalize whitespace for comparison (collapse runs of whitespace)."""
    return " ".join(text.split())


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
    """Upload or update a single prompt in Bedrock Prompt Management.

    Returns True on success, False on failure.
    """
    variant = _build_variant(prompt_def)
    content_preview = textwrap.shorten(prompt_def["content"], width=80, placeholder="...")

    existing_id = _get_prompt_id_by_name(client, name, cache)

    if dry_run:
        action = "UPDATE" if existing_id else "CREATE"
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
        if existing_id:
            client.update_prompt(
                promptIdentifier=existing_id,
                name=name,
                description=prompt_def["description"],
                variants=[variant],
            )
            print(f"  UPDATED: {name} (id: {existing_id})")
        else:
            resp = client.create_prompt(
                name=name,
                description=prompt_def["description"],
                variants=[variant],
            )
            # Cache the newly created prompt ID
            new_id = resp.get("id", "unknown")
            new_arn = resp.get("arn", "")
            cache[name] = {"id": new_id, "arn": new_arn}
            print(f"  CREATED: {name} (id: {new_id})")
        return True
    except ClientError as exc:
        code = exc.response["Error"]["Code"]
        msg = exc.response["Error"]["Message"]
        print(f"  FAIL — {name}: {code}: {msg}")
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
    """Verify a prompt exists in Bedrock and matches local content.

    Returns True if verified, False if mismatch or missing.
    """
    prompt_id = _get_prompt_id_by_name(client, name, cache)
    if not prompt_id:
        print(f"  MISSING: {name} — not found in Bedrock")
        return False

    try:
        resp = client.get_prompt(promptIdentifier=prompt_id)
    except ClientError as exc:
        code = exc.response["Error"]["Code"]
        if code in ("ResourceNotFoundException", "ValidationException"):
            print(f"  MISSING: {name} (id: {prompt_id}) — not found in Bedrock")
            return False
        print(f"  ERROR: {name} — {code}: {exc.response['Error']['Message']}")
        return False

    variants = resp.get("variants", [])
    if not variants:
        print(f"  FAIL: {name} (id: {prompt_id}) — no variants found")
        return False

    template_config = variants[0].get("templateConfiguration", {})
    text_config = template_config.get("text", {})
    remote_text = text_config.get("text", "")

    local_normalized = _normalize_whitespace(prompt_def["content"])
    remote_normalized = _normalize_whitespace(remote_text)

    if local_normalized == remote_normalized:
        print(f"  OK: {name} (id: {prompt_id}) — content matches")
        return True
    else:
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
            env_key = f"BEDROCK_PROMPT_ID_{name.upper()}"
            print(f"  {env_key}={cache[name]['id']}")
    print("-" * 60)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Upload local prompts to AWS Bedrock Prompt Management and verify them."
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
    print("  Bedrock Prompt Management — Upload & Verify")
    print("=" * 60)
    print(f"  AWS_REGION    : {settings.aws_region}")
    print(f"  ENDPOINT_URL  : {settings.aws_endpoint_url or '(default AWS)'}")
    print(f"  Prompts       : {len(PROMPTS)}")
    print(f"  Mode          : {'verify-only' if args.verify else ('dry-run' if args.dry_run else 'upload + verify')}")
    print()

    client = _get_bedrock_agent_client()

    # Build ID cache upfront — single API call to list all prompts
    print("[0] Building prompt ID cache ...")
    cache = _build_prompt_id_cache(client)
    cached_names = [n for n in PROMPTS if n in cache]
    print(f"  Found {len(cached_names)} existing prompt(s): {cached_names}")
    print()

    success_count = 0
    fail_count = 0

    if not args.verify:
        print("[1] Uploading prompts ...")
        for name, prompt_def in PROMPTS.items():
            ok = upload_prompt(client, name, prompt_def, cache, dry_run=args.dry_run)
            if ok:
                success_count += 1
            else:
                fail_count += 1
        print()

    if not args.dry_run:
        step = "[2]" if not args.verify else "[1]"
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

    # Always export IDs if requested, or after successful upload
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
