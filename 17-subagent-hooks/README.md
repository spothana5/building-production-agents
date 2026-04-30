# Tutorial 17 — Subagent Hooks

## TL;DR

Register `SubagentStart` and `SubagentStop` lifecycle hooks. Track which sub-agents fired, when, and how long they ran.

## What you'll learn

- The hook protocol in claude-agent-sdk
- Tracking sub-agent lifecycle
- Building observability around multi-agent flows

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `subagent_hooks.py`** lives at the project root (`../subagent_hooks.py`). Open it alongside this README. It has extensive teaching comments. Production — Subagent Hooks.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 17-subagent-hooks
python example.py
```

## What's special

SubagentTrackingAgent demonstrates lifecycle hooks

## Walkthrough

The example imports the focal class from the project-root `subagent_hooks.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../subagent_hooks.py
```

Read `subagent_hooks.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 18 — Claude Code-compatible logger.
