# Tutorial 21 — Lifecycle

## TL;DR

Add robust cleanup with garbage collection and error-recovery patterns. Prevents zombie subprocesses and resource leaks in long-running agents.

## What you'll learn

- Why agent cleanup is hard
- The async-context-manager pattern
- When and how to call gc.collect()

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `lifecycle.py`** lives at the project root (`../lifecycle.py`). Open it alongside this README. It has extensive teaching comments. Production — Lifecycle.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 21-lifecycle
python example.py
```

## What's special

RobustAgent demonstrates safe cleanup under all error conditions

## Walkthrough

The example imports the focal class from the project-root `lifecycle.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../lifecycle.py
```

Read `lifecycle.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 22 — Prefix. Multi-agent output discrimination.
