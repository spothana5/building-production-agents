# Tutorial 20 — Permissions

## TL;DR

Implement custom tool authorization callbacks. The agent must ask before sensitive tools run; unsafe tools can be blocked outright.

## What you'll learn

- The `can_use_tool` callback
- Allow/deny/ask patterns
- Building per-tool security policies

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `permissions.py`** lives at the project root (`../permissions.py`). Open it alongside this README. It has extensive teaching comments. Production — Permissions.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 20-permissions
python example.py
```

## What's special

PermissionAgent demonstrates the callback pattern

## Walkthrough

The example imports the focal class from the project-root `permissions.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../permissions.py
```

Read `permissions.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 21 — Lifecycle. Robust cleanup patterns.
