# Tutorial 18 — Claude Code Logger

## TL;DR

Write JSONL logs in the exact format Claude Code itself uses, so your tool's logs are interoperable with Claude Code's session viewers.

## What you'll learn

- The Claude Code JSONL format
- Why interoperability matters
- How parent/child sessions are tracked

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `cc_logger.py`** lives at the project root (`../cc_logger.py`). Open it alongside this README. It has extensive teaching comments. Production — CC Logger.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 18-claude-code-logger
python example.py
```

## What's special

ClaudeCodeLogger emits CC-compatible logs

## Walkthrough

The example imports the focal class from the project-root `cc_logger.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../cc_logger.py
```

Read `cc_logger.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 19 — Syntax highlighting for tool output.
