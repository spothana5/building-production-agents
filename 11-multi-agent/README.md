# Tutorial 11 — Multi Agent

## TL;DR

Build multi-agent systems: one agent spawning sub-agents, teams of cooperating agents, hierarchical coordination. The capstone of the educational track.

## What you'll learn

- Spawning sub-agents
- Parent/child message passing
- Teams of agents working together

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo |
| `README.md` | This walkthrough |

> **The focal source — `multi.py`** lives at the project root (`../multi.py`). Open it alongside this README. It has extensive teaching comments. Layer 10 — Multi-Agent.

## Setup

Uses the **shared root venv** (claude-agent-sdk + pyyaml + pygments + dotenv). See the [project README](../README.md#one-time-setup-do-this-first) if you haven't done the one-time setup.

## Run it

```bash
cd 11-multi-agent
python example.py
```

## What's special

MultiAgent + AgentTeam patterns

## Walkthrough

The example imports the focal class from the project-root `multi.py`:

```python
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# imports from ../multi.py
```

Read `multi.py` end-to-end — its docstring at the top explains the design. Then trace `example.py` against it. Two short files, one concept.

## Concept check

- [ ] What pattern from earlier tutorials is this building on?
- [ ] Why is this concept its own layer rather than part of `Agent`?
- [ ] When would you use this vs. a more basic agent?
- [ ] How does this affect cost/latency/complexity?

## What's next

Tutorial 12 — The first production hardening: timeouts.
