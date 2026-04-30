# Tutorial 16 — Multi Provider

## TL;DR

Route the same agent through Anthropic API, AWS Bedrock, or Google Vertex AI by changing one config field. Cross-cloud portability.

## What you'll learn

- The `provider` field
- Cross-region inference profiles for Bedrock
- Auto-detection from env vars

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `providers.py`** lives at the project root (`../providers.py`). Open it alongside this README. It has extensive teaching comments. Production — Multi-Provider.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 16-multi-provider
python example.py
```

## What's special

Resolves the right model ID for each provider

## Walkthrough

The example imports the focal class from the project-root `providers.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../providers.py
```

Read `providers.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 17 — Subagent hooks. Track sub-agent lifecycles.
