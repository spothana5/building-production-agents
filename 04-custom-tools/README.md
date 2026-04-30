# Tutorial 04 — Custom Tools

## TL;DR

Define your own tools the agent can call. Build a `ToolRegistry`, declare functions with input schemas, and watch Claude pick from your custom tool list.

## What you'll learn

- The `ToolRegistry` pattern
- Declaring tool schemas
- How custom tools integrate with the agent loop
- Why MCP servers are the standard way to expose tools to Claude

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `tools.py`** lives at the project root (`../tools.py`). Open it alongside this README. It has extensive teaching comments. Layer 4 — Custom Tools.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 04-custom-tools
python example.py
```

## What's special

ToolRegistry collects custom tools; this example demonstrates the registration pattern

## Walkthrough

The example imports the focal class from the project-root `tools.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../tools.py
```

Read `tools.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 05 — Planning. Wrap the Agent with task-decomposition prompting.
