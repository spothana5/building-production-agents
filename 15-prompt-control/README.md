# Tutorial 15 — Prompt Control

## TL;DR

Take full control over the system prompt format using dict-form configuration. The advanced way to customize Claude Code's base behavior.

## What you'll learn

- The dict form of `system_prompt`
- When to use preset vs append vs override
- Power-user customization

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `prompts.py`** lives at the project root (`../prompts.py`). Open it alongside this README. It has extensive teaching comments. Production — Prompt Control.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 15-prompt-control
python example.py
```

## What's special

AdvancedPromptAgent demonstrates the dict-form system prompt

## Walkthrough

The example imports the focal class from the project-root `prompts.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../prompts.py
```

Read `prompts.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 16 — Multi-provider. Same code on Anthropic / Bedrock / Vertex.
