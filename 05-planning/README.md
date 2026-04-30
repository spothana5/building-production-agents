# Tutorial 05 — Planning

## TL;DR

Wrap an `Agent` with a planning system prompt that decomposes complex tasks into steps before acting. Same agent core; different system prompt.

## What you'll learn

- Task decomposition via prompt engineering
- The `PlanningAgent` subclass pattern
- When to plan-first vs. act-first

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `planning.py`** lives at the project root (`../planning.py`). Open it alongside this README. It has extensive teaching comments. Layer 3 — Planning.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 05-planning
python example.py
```

## What's special

PlanningAgent runs the same loop as Agent but with a planning-oriented system prompt

## Walkthrough

The example imports the focal class from the project-root `planning.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../planning.py
```

Read `planning.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 06 — The reasoning loop. Multi-step think→act→observe cycles.
