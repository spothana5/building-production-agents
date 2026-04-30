# Tutorial 10 — Session Logging

## TL;DR

Persist every agent interaction as JSONL — every prompt, response, tool call, and result. The foundation of audit trails and replay debugging.

## What you'll learn

- JSONL session log format
- Logging agent events
- Replaying past sessions

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `logging_.py`** lives at the project root (`../logging_.py`). Open it alongside this README. It has extensive teaching comments. Layer 9 — Session Logging.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 10-session-logging
python example.py
```

## What's special

LoggedAgent + SessionLogger example

## Walkthrough

The example imports the focal class from the project-root `logging_.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../logging_.py
```

Read `logging_.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 11 — Multi-agent. Hierarchies and teams.
