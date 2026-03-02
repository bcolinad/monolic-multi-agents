# Prompt Upload Sync Rule

**This is a MANDATORY rule.** Whenever a prompt template is added, modified, or removed, the corresponding upload scripts MUST be updated in the SAME task.

## When to Trigger

Any change that touches:
- `src/agents/*/prompts/*.py` — agent prompt templates (brain, supervisor, voice)
- `src/self_improvement/prompts/*.py` — self-improvement prompt templates

## What to Update

### 1. `scripts/upload_prompts_to_bedrock.py`

| What Changed | Required Update |
|---|---|
| New prompt module added | Add import for the new `*_SYSTEM` and `*_USER` constants |
| New prompt constants | Add entries to the `PROMPTS` registry dict |
| Prompt renamed | Update the import and the registry key |
| Prompt removed | Remove the import and the registry entry |

### 2. `scripts/upload_prompts_to_vertexai.py`

Same updates as the Bedrock script — both scripts MUST stay in sync.

### 3. `src/self_improvement/prompts/proposal_generator.py` `_PROMPT_REGISTRY`

If new **brain** prompts are added, also add them to the `_PROMPT_REGISTRY` dict in the proposal generator so the self-improvement system can propose improvements for the new prompts.

## Naming Convention

Follow the existing naming pattern for registry entries:

- `{topic}_system` — for system prompt constants (e.g., `research_system`, `classify_intent_system`)
- `{topic}_user` — for user template constants (e.g., `research_user`, `classify_intent_user`)

## After Changes

Remind the user to run the upload scripts to sync prompts with cloud providers:

```bash
uv run python scripts/upload_prompts_to_bedrock.py
uv run python scripts/upload_prompts_to_vertexai.py
```

## Verification

After updating, verify that:
1. Both scripts have identical `PROMPTS` registry entries
2. All prompt modules under `src/agents/*/prompts/` and `src/self_improvement/prompts/` are represented
3. Import paths are correct and the script can be parsed without errors
