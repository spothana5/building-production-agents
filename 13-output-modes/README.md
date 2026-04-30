# Tutorial 13 — Output Modes

## TL;DR

Switch between `pretty` (formatted streaming) and `raw_json` (newline-delimited JSON) output. Same agent, two consumption patterns: humans vs machines.

## What you'll learn

- The `pretty` vs `raw_json` modes
- When to use each
- How streaming events get formatted differently

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `output_modes.py`** lives at the project root (`../output_modes.py`). Open it alongside this README. It has extensive teaching comments. Production — Output Modes.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 13-output-modes
python example.py
```

## What's special

DualModeAgent runs the same prompt in both modes

## Walkthrough

The example imports the focal class from the project-root `output_modes.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../output_modes.py
```

Read `output_modes.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 14 — Context files. Inject docs into the system prompt.
