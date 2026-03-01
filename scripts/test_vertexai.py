#!/usr/bin/env python3
"""Diagnostic script to test Google Vertex AI connectivity.

Usage:
  uv run python scripts/test_vertexai.py                   # list models only
  uv run python scripts/test_vertexai.py gemini-2.0-flash   # list + invoke
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def main() -> None:
    model_id = sys.argv[1] if len(sys.argv) >= 2 else None

    from src.config import get_settings

    settings = get_settings()
    credentials_file = settings.google_credentials_file
    project = settings.google_project
    location = settings.google_location

    print("=" * 60)
    print("  Google Vertex AI — Connectivity Diagnostic")
    print("=" * 60)
    print(f"  GOOGLE_CREDENTIALS_FILE : {credentials_file}")
    print(f"  GOOGLE_PROJECT          : {project or '(not set)'}")
    print(f"  GOOGLE_LOCATION         : {location}")
    print(f"  MODEL_ID                : {model_id or '(none — list only)'}")
    print(f"  GOOGLE_MAX_TOKENS       : {settings.google_max_tokens}")
    print(f"  GOOGLE_TEMPERATURE      : {settings.google_temperature}")
    print(f"  GOOGLE_THINKING_BUDGET  : {settings.google_thinking_budget}")
    print()

    # ── 1. Credentials file ──────────────────────────────
    print("[1] Checking Google credentials file ...")
    cred_path = Path(credentials_file)
    if not cred_path.is_absolute():
        cred_path = Path.cwd() / cred_path

    if not cred_path.exists():
        print(f"  FAIL — File not found: {cred_path}")
        print("  Fix: place your service-account JSON key at the path above")
        sys.exit(1)

    os.environ.setdefault("GOOGLE_APPLICATION_CREDENTIALS", str(cred_path))
    print(f"  OK — Found: {cred_path}")

    # ── 2. List models via google-genai SDK ──────────────
    print()
    print("[2] Listing Vertex AI generative models ...")
    try:
        from google import genai

        client = genai.Client(
            vertexai=True,
            project=project or None,
            location=location or None,
        )
        raw_models = list(client.models.list(config={"page_size": 100}))
        _PREFIX = "publishers/google/models/"
        generative = []
        for m in raw_models:
            name = m.name or ""
            if name.startswith(_PREFIX):
                name = name[len(_PREFIX):]
            if not name.startswith("gemini"):
                continue
            if "embedding" in name:
                continue
            marker = "  <-- YOUR MODEL" if model_id and name == model_id else ""
            generative.append(name)
            print(f"    {name}{marker}")

        print(f"  Found {len(generative)} generative model(s) (of {len(raw_models)} total)")

        if model_id and model_id not in generative:
            print()
            print(f"  WARNING: model '{model_id}' is NOT in the list above.")
    except ImportError:
        print("  FAIL — google-genai SDK not installed.")
        print("  Fix: uv sync --extra vertexai")
        sys.exit(1)
    except Exception as e:
        print(f"  FAIL — {type(e).__name__}: {e}")

    if not model_id:
        print()
        print("No model_id provided — skipping invoke tests.")
        print("Re-run with a model ID to test invocation:")
        print("  uv run python scripts/test_vertexai.py <model_id>")
        print()
        print("=" * 60)
        print("Done.")
        return

    # ── 3. Invoke model via google-genai SDK ─────────────
    print()
    print("[3] Invoking model via google-genai SDK ...")
    try:
        from google import genai

        client = genai.Client(
            vertexai=True,
            project=project or None,
            location=location or None,
        )
        response = client.models.generate_content(
            model=model_id,
            contents="Say hello in one word.",
            config={"max_output_tokens": 32, "temperature": 0.1},
        )
        print(f"  OK — Model responded: {response.text!r}")
    except Exception as e:
        print(f"  FAIL — {type(e).__name__}: {e}")

    # ── 4. LangChain ChatGoogleGenerativeAI ──────────────
    print()
    print("[4] Testing via LangChain ChatGoogleGenerativeAI ...")
    try:
        from langchain_google_genai import ChatGoogleGenerativeAI

        kwargs: dict[str, object] = {
            "model": model_id,
            "vertexai": True,
            "temperature": 0.1,
            "max_output_tokens": 32,
            "timeout": settings.google_request_timeout,
        }
        if project:
            kwargs["project"] = project
        if location:
            kwargs["location"] = location

        llm = ChatGoogleGenerativeAI(**kwargs)
        response = llm.invoke("Say hello in one word.")
        print(f"  OK — ChatGoogleGenerativeAI responded: {response.content!r}")
    except ImportError:
        print("  FAIL — langchain-google-genai not installed.")
        print("  Fix: uv sync --extra vertexai")
    except Exception as e:
        print(f"  FAIL — {type(e).__name__}: {e}")

    print()
    print("=" * 60)
    print("Done.")


if __name__ == "__main__":
    main()
