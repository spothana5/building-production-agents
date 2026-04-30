# Tutorial 06 — Reasoning Loop

## TL;DR

Build a `ReasoningAgent` that runs multiple `think → act → observe` cycles, like ReAct. Each iteration calls Claude, runs tools, and continues until the task is done.

## What you'll learn

- The ReAct pattern
- Multi-step agent reasoning
- How to bound reasoning loops with iteration caps

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `loop.py`** lives at the project root (`../loop.py`). Open it alongside this README. It has extensive teaching comments. Layer 6 — Reasoning Loop.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 06-reasoning-loop
python example.py
```

## What's special

ReasoningAgent extends Agent for multi-step task completion

## Walkthrough

The example imports the focal class from the project-root `loop.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../loop.py
```

Read `loop.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 07 — Memory. Make the agent remember across calls.
