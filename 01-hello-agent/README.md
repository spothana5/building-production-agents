# Tutorial 01 — Hello Agent

## TL;DR

Build a working Claude agent in ~30 lines: instantiate an `Agent` dataclass, call `agent.run(prompt)`, see streaming output and metrics. **The simplest possible foundation** — every other tutorial in this series builds on top of it.

## What you'll learn

- The basic shape of an `Agent` dataclass
- How to run a prompt and stream output
- How to access cost and turn metrics afterwards

## Files

| File | Purpose |
|--|--|
| `example.py` | The 30-line runnable demo |
| `README.md` | This walkthrough |

> **The `Agent` class lives at the project root** (`../agent.py`). Every tutorial in this series imports from there. Tutorial 02 explains `../models.py`; Tutorial 03 explains `../agent.py` in depth. Open them alongside this README.

## Setup

Uses the **shared venv at the project root**. If you haven't done the one-time setup yet, see the [project README](../README.md#one-time-setup-do-this-first).

```bash
# From the project root
source .venv/bin/activate
cd 01-hello-agent
```

## Run it

```bash
python example.py
# or
python example.py "What is the speed of light?"
```

You should see:
1. Streaming output as Claude answers
2. A final cost line:
   ```
   Cost: $0.0023
   Turns: 1
   ```

## Walkthrough — what each line does

```python
agent = Agent(
    model="sonnet",                # ← alias; resolved to "claude-sonnet-4-6" internally
    allowed_tools=[],              # ← no tools = chat-only
    system_prompt="Be concise.",   # ← appended to Claude Code's base prompt
    title="HELLO AGENT",           # ← display label in pretty output
)
```

The `Agent` is a **dataclass** — a Python class auto-generated from field declarations. Every config option is just a field. No hidden state, no complex initialization.

```python
await agent.run(prompt)
```

This single line:
1. Creates a `ClaudeSDKClient` from your config
2. Connects to the Claude Agent SDK
3. Sends the prompt
4. Iterates over streaming messages
5. Prints text as it arrives
6. Cleans up when done

```python
if agent.result_message:
    print(f"Cost: ${agent.result_message.total_cost_usd:.4f}")
```

After `run()` completes, `agent.result_message` holds metrics: cost, token usage, turn count, model used. **You don't compute costs by hand** — the SDK reports them.

## What's hidden (and what later tutorials reveal)

This tutorial **deliberately hides** all the complexity:
- The streaming loop ← Tutorial 03
- Tool dispatch ← Tutorial 04
- Memory ← Tutorial 07
- Multi-step reasoning ← Tutorial 06

You'll see how each works in its own tutorial. For now, you're driving a polished car without knowing how the engine works. That's fine.

## Concept check

- [ ] What does `model="sonnet"` resolve to internally?
- [ ] What happens if you set `allowed_tools=[]`?
- [ ] Where do cost metrics live after `run()` completes?
- [ ] Why is `Agent` a `@dataclass` and not a regular class?

(Answers: 1 = `claude-sonnet-4-6`, the full model ID. 2 = the agent has no tools, becomes chat-only. 3 = `agent.result_message`. 4 = dataclasses are declarative — every config field is visible at the top, no hidden `__init__` code.)

## What's next

Tutorial 02 — Model resolution. We'll open up `models.py` and understand how `"sonnet"` becomes `"claude-sonnet-4-6"`. The first peek under the hood.
