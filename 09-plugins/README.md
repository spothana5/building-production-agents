# Tutorial 09 — Plugins

## TL;DR

Load agent definitions from markdown files with YAML frontmatter. The same idea as Claude Code's subagents — declarative agent config separate from code.

## What you'll learn

- YAML frontmatter parsing
- The plugin file format
- Loading agents from disk

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `plugins.py`** lives at the project root (`../plugins.py`). Open it alongside this README. It has extensive teaching comments. Layer 8 — Plugin Loader.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 09-plugins
python example.py
```

## What's special

PluginLoader reads markdown agent definitions and configures Agent instances

## Walkthrough

The example imports the focal class from the project-root `plugins.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../plugins.py
```

Read `plugins.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 10 — Session logging. Persist every interaction.
