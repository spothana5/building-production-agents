# Tutorial 08 — Structured Output

## TL;DR

Constrain Claude to return JSON matching a schema using the `output_format` parameter. Critical for app integrations where you need parseable data.

## What you'll learn

- The `output_format` parameter
- JSON Schema design
- Why structured output beats string parsing

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `structured.py`** lives at the project root (`../structured.py`). Open it alongside this README. It has extensive teaching comments. Layer 7 — Structured Output.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 08-structured-output
python example.py
```

## What's special

StructuredAgent demo extracting fields into a typed dict

## Walkthrough

The example imports the focal class from the project-root `structured.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../structured.py
```

Read `structured.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 09 — Plugins. Define agents in markdown files.
