#!/usr/bin/env python3
"""Diagnostic script to test AWS Bedrock connectivity.

Usage:
  uv run python scripts/test_bedrock.py                                          # list models only
  uv run python scripts/test_bedrock.py anthropic.claude-sonnet-4-20250514-v1:0  # list + invoke
"""

from __future__ import annotations

import json
import sys

import boto3
from botocore.exceptions import ClientError, NoCredentialsError


def main() -> None:
    model_id = sys.argv[1] if len(sys.argv) >= 2 else None

    from src.config import get_settings

    settings = get_settings()
    region = settings.aws_region

    print("=" * 60)
    print("  AWS Bedrock — Connectivity Diagnostic")
    print("=" * 60)
    print(f"  AWS_REGION           : {region}")
    print(f"  MODEL_ID             : {model_id or '(none — list only)'}")
    print(f"  BEDROCK_ENDPOINT_URL : {settings.bedrock_endpoint_url or '(default AWS)'}")
    print()

    # ── 1. AWS credentials ───────────────────────────────
    print("[1] Checking AWS credentials ...")
    try:
        sts = boto3.client("sts", region_name=region)
        identity = sts.get_caller_identity()
        print(f"  OK — Account: {identity['Account']}, ARN: {identity['Arn']}")
    except NoCredentialsError:
        print("  FAIL — No AWS credentials found.")
        print("  Fix: set AWS_ACCESS_KEY_ID / AWS_SECRET_ACCESS_KEY or AWS_PROFILE")
        sys.exit(1)
    except ClientError as e:
        print(f"  FAIL — {e}")
        sys.exit(1)

    # ── 2. List foundation models ────────────────────────
    print()
    print("[2] Listing Anthropic foundation models ...")
    try:
        bedrock_kwargs: dict[str, str] = {}
        if settings.bedrock_endpoint_url:
            bedrock_kwargs["endpoint_url"] = settings.bedrock_endpoint_url

        bedrock = boto3.client("bedrock", region_name=region, **bedrock_kwargs)  # type: ignore[arg-type]
        response = bedrock.list_foundation_models(byProvider="Anthropic")
        all_models = response.get("modelSummaries", [])
        models = []
        for m in all_models:
            if m.get("modelLifecycle", {}).get("status") != "ACTIVE":
                continue
            inference_types = set(m.get("inferenceTypesSupported", []))
            if inference_types == {"PROVISIONED"}:
                continue
            models.append(m)

        print(f"  Found {len(models)} on-demand Anthropic model(s) (of {len(all_models)} total):")
        for m in models:
            mid = f"us.{m['modelId']}"
            inference = m.get("inferenceTypesSupported", [])
            marker = "  <-- YOUR MODEL" if model_id and mid == model_id else ""
            print(f"    {mid}  (inference: {inference}){marker}")

        if model_id:
            model_ids = [f"us.{m['modelId']}" for m in models]
            if model_id not in model_ids:
                print()
                print(f"  WARNING: model '{model_id}' is NOT in the list.")
                claude_models = [mid for mid in model_ids if "claude" in mid.lower()]
                if claude_models:
                    print(f"  Available Claude models: {claude_models}")
    except ClientError as e:
        print(f"  FAIL — {e}")

    if not model_id:
        print()
        print("No model_id provided — skipping invoke tests.")
        print("Re-run with a model ID to test invocation:")
        print("  uv run python scripts/test_bedrock.py <model_id>")
        print()
        print("=" * 60)
        print("Done.")
        return

    # ── 3. Invoke model directly ─────────────────────────
    print()
    print("[3] Invoking model via boto3 bedrock-runtime ...")
    try:
        rt_kwargs: dict[str, str] = {"region_name": region}
        if settings.bedrock_endpoint_url:
            rt_kwargs["endpoint_url"] = settings.bedrock_endpoint_url

        bedrock_runtime = boto3.client("bedrock-runtime", **rt_kwargs)
        body = json.dumps(
            {
                "anthropic_version": "bedrock-2023-05-31",
                "max_tokens": 32,
                "messages": [{"role": "user", "content": "Say hello in one word."}],
            }
        )
        response = bedrock_runtime.invoke_model(
            modelId=model_id,
            contentType="application/json",
            accept="application/json",
            body=body,
        )
        result = json.loads(response["body"].read())
        content = result.get("content", [{}])[0].get("text", "")
        print(f"  OK — Model responded: {content!r}")
    except ClientError as e:
        code = e.response["Error"]["Code"]
        msg = e.response["Error"]["Message"]
        print(f"  FAIL — {code}: {msg}")
        if code == "ValidationException" and "model identifier is invalid" in msg:
            print(f"  The model ID '{model_id}' is not valid in {region}.")
            print(f"  Check: https://{region}.console.aws.amazon.com/bedrock/home?region={region}#/modelaccess")
        elif code == "AccessDeniedException":
            print("  Your IAM role does not have access to this model.")
            print(f"  Enable at: https://{region}.console.aws.amazon.com/bedrock/home?region={region}#/modelaccess")

    # ── 4. LangChain ChatBedrock ─────────────────────────
    print()
    print("[4] Testing via LangChain ChatBedrock ...")
    try:
        from langchain_aws import ChatBedrock

        llm_kwargs: dict[str, object] = {
            "model_id": model_id,
            "region_name": region,
            "model_kwargs": {"max_tokens": 32, "temperature": 0.1},
        }
        if settings.bedrock_endpoint_url:
            llm_kwargs["endpoint_url"] = settings.bedrock_endpoint_url

        llm = ChatBedrock(**llm_kwargs)
        response = llm.invoke("Say hello in one word.")
        print(f"  OK — ChatBedrock responded: {response.content!r}")
    except Exception as e:
        print(f"  FAIL — {type(e).__name__}: {e}")

    print()
    print("=" * 60)
    print("Done.")


if __name__ == "__main__":
    main()
