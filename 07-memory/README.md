# Tutorial 07 — Memory

## TL;DR

Add a `MemoryStore` to your agent: short-term (conversation history) and long-term (key-value persistence). Now the agent remembers across runs.

## What you'll learn

- Short-term vs long-term memory
- How memory injects into the system prompt
- Persisting state across agent runs

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `memory.py`** lives at the project root (`../memory.py`). Open it alongside this README. It has extensive teaching comments. Layer 5 — Memory.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 07-memory
python example.py
```

## What's special

MemoryStore + Agent composition example

## Walkthrough

The example imports the focal class from the project-root `memory.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../memory.py
```

Read `memory.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 08 — Structured output. Constrain Claude to JSON schemas.
