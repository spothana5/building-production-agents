# Tutorial 19 — Syntax Highlighting

## TL;DR

Colorize the agent's tool input output in the terminal using Pygments. Bash commands look like Bash, Python looks like Python, JSON gets indented.

## What you'll learn

- Pygments lexer auto-detection
- Per-tool formatting rules
- Terminal-friendly color schemes

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `highlighting.py`** lives at the project root (`../highlighting.py`). Open it alongside this README. It has extensive teaching comments. Production — Syntax Highlighting.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 19-syntax-highlighting
python example.py
```

## What's special

highlight_tool_input formats arbitrary tool input nicely

## Walkthrough

The example imports the focal class from the project-root `highlighting.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../highlighting.py
```

Read `highlighting.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 20 — Permissions. Custom tool authorization.
