# Tutorial 14 — Context Files

## TL;DR

Inject files (CLAUDE.md, API docs, config) into the agent's system prompt automatically. Cleaner than pasting massive prompts.

## What you'll learn

- Loading context files at startup
- How files become system prompt extensions
- When context files beat prompt engineering

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `context.py`** lives at the project root (`../context.py`). Open it alongside this README. It has extensive teaching comments. Production — Context Files.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 14-context-files
python example.py
```

## What's special

ContextAgent reads `context_files` paths and prepends their contents to the system prompt

## Walkthrough

The example imports the focal class from the project-root `context.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../context.py
```

Read `context.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 15 — Prompt control. Take full control of the system prompt format.
