# Tutorial 22 — Prefix

## TL;DR

Add an output prefix to every log line, so you can tell which agent produced which output when running multiple agents in parallel.

## What you'll learn

- The `output_prefix` field
- Multi-agent log discrimination
- Visual nesting of parent/child output

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `prefix.py`** lives at the project root (`../prefix.py`). Open it alongside this README. It has extensive teaching comments. Production — Output Prefix.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 22-prefix
python example.py
```

## What's special

PrefixedAgent labels every line of output

## Walkthrough

The example imports the focal class from the project-root `prefix.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../prefix.py
```

Read `prefix.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Capstone: Open `claude_gen_agent.py` from /Users/spothana/QADocs/AMS/claude-gen-agent/. You'll recognize every line.
