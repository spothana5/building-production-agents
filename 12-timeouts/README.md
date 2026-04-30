# Tutorial 12 — Timeouts

## TL;DR

Add timeout protection to prevent agents from hanging: stream timeouts, per-tool-call timeouts, and SDK initialization timeouts. Production-grade resilience.

## What you'll learn

- Why agents hang in production
- The three timeout layers
- How to configure them per use case

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `timeout.py`** lives at the project root (`../timeout.py`). Open it alongside this README. It has extensive teaching comments. Production — Timeout Protection.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 12-timeouts
python example.py
```

## What's special

TimeoutAgent demonstrates all three timeout types

## Walkthrough

The example imports the focal class from the project-root `timeout.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../timeout.py
```

Read `timeout.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 13 — Output modes (pretty vs raw_json).
