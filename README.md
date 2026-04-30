# Build a Production Agent Framework, Layer by Layer

A 22-tutorial series that walks you through every concept in `claude-gen-agent` — by **building each piece yourself** in small, runnable lessons. Source-derived from the `agent_basics` reference implementation.

## What this series teaches

By the end, you'll have re-implemented (and deeply understood) every feature of `claude-gen-agent`:

- The streaming agent loop (the heart of the SDK)
- Tools, planning, memory, multi-step reasoning
- Structured output, plugins, JSONL logging, multi-agent
- Production hardening: timeouts, multi-provider, hooks, permissions, lifecycle

You'll also know **when and why** each feature exists — so you can pick the right wrapper layer for any agent project.

---

## Tutorial roadmap

### Foundations (Tutorials 01-11) — the core agent framework

| # | Tutorial | What it teaches |
|---|--|--|
| 01 | [01-hello-agent](01-hello-agent/) | Instantiate `Agent`, run a prompt, see metrics |
| 02 | [02-model-resolution](02-model-resolution/) | `MODEL_CATALOG`, alias resolution (`sonnet` → real ID) |
| 03 | [03-streaming-loop](03-streaming-loop/) | The agent dataclass, streaming events, `StreamState` |
| 04 | [04-custom-tools](04-custom-tools/) | Define your own tools via `ToolRegistry` |
| 05 | [05-planning](05-planning/) | Task decomposition via system prompt |
| 06 | [06-reasoning-loop](06-reasoning-loop/) | Multi-step think→act→observe cycle |
| 07 | [07-memory](07-memory/) | Short-term + long-term memory |
| 08 | [08-structured-output](08-structured-output/) | JSON-schema validated responses |
| 09 | [09-plugins](09-plugins/) | Plugin loader + agent definition files |
| 10 | [10-session-logging](10-session-logging/) | JSONL session logs for replay/audit |
| 11 | [11-multi-agent](11-multi-agent/) | Spawning sub-agents, parent/child coordination |

### Production hardening (Tutorials 12-22) — features that make it ship-ready

| # | Tutorial | What it teaches |
|---|--|--|
| 12 | [12-timeouts](12-timeouts/) | Stream / tool / init timeout protection |
| 13 | [13-output-modes](13-output-modes/) | `pretty` vs `raw-json` output modes |
| 14 | [14-context-files](14-context-files/) | Inject docs into system prompt |
| 15 | [15-prompt-control](15-prompt-control/) | Dict-form system prompts, full control |
| 16 | [16-multi-provider](16-multi-provider/) | Anthropic / Bedrock / Vertex resolution |
| 17 | [17-subagent-hooks](17-subagent-hooks/) | `SubagentStart`/`SubagentStop` lifecycle hooks |
| 18 | [18-claude-code-logger](18-claude-code-logger/) | Claude Code-compatible JSONL format |
| 19 | [19-syntax-highlighting](19-syntax-highlighting/) | Pygments-formatted tool output |
| 20 | [20-permissions](20-permissions/) | `can_use_tool` callback + `disallowed_tools` |
| 21 | [21-lifecycle](21-lifecycle/) | GC + robust cleanup |
| 22 | [22-prefix](22-prefix/) | Output prefixing for multi-agent nesting |

### Capstone

**Tutorial 23: Reading `claude_gen_agent.py`** — by now you've built every piece. Open the real wrapper and you'll recognize every line.

---

## How to use this series

1. **Set up once at the project root** (instructions below). One venv, one `.env`, all dependencies.
2. **Then `cd` into each tutorial folder** and run `python example.py`.
3. Each tutorial's `README.md` follows the same structure: TL;DR, what you'll learn, walkthrough, concept check.
4. Run tutorials in order if you're new — each adds **one** new concept to the previous baseline.

## Prerequisites

- Python 3.10+
- The Claude Code CLI installed (the SDK underneath uses it)
- An Anthropic API key OR AWS Bedrock credentials

```bash
# Install Claude Code CLI (if not already)
curl -fsSL https://claude.com/install.sh | bash

# Verify
claude --version
```

## Project layout

```
building-production-agents/
├── agent.py              ← shared Agent class (Tutorial 03 walks through this)
├── models.py             ← shared model alias resolver (Tutorial 02)
├── requirements.txt      ← shared dependencies
├── .env.example          ← shared credentials template
│
├── 01-hello-agent/       ← uses ../agent.py + ../models.py
│   ├── example.py
│   └── README.md
├── 02-model-resolution/  ← demonstrates ../models.py
│   ├── example.py
│   └── README.md
└── ... (more tutorials)
```

`agent.py` and `models.py` live **at the project root** so every tutorial uses the same source. Tutorial example files use `sys.path` manipulation to import them — no installs, no duplication.

## One-time setup (do this first)

```bash
cd /Users/spothana/personal_projects/building-production-agents

# Create the shared venv
python3 -m venv .venv
source .venv/bin/activate

# Install shared dependencies (claude-agent-sdk, pyyaml, pygments, dotenv)
pip install -r requirements.txt

# Set up credentials
cp .env.example .env
# Edit .env — paste your Anthropic API key OR AWS Bedrock creds
```

After this one-time setup, every tutorial just runs:

```bash
source .venv/bin/activate    # if not already active
cd 01-hello-agent
python example.py
```

No per-tutorial venv. No per-tutorial install. No agent_basics package install. **Set up once, run anywhere.**

## What this series is NOT

- ❌ A `claude-agent-sdk` reference manual (Anthropic owns that)
- ❌ A guide to using Claude Code as a tool (that's separate)
- ❌ A copy-paste cookbook (we explain the *why*)

## What it IS

- ✅ A bottom-up tour of every feature in `claude-gen-agent`
- ✅ 22 small, runnable, focused lessons
- ✅ Building blocks you can actually understand

---

## Suggested learning order

If you're new: 01 → 02 → 03 → ... → 22, in order.

If you have specific interests:
- **Just want to use the agent loop:** 01-03, then 13 (modes), 16 (provider)
- **Building a multi-agent system:** 01-03, 11, 17
- **Production deployment:** 01-03, 10, 12, 18, 20

## Inspiration

Source files lived in `~/personal_projects/agent_basics/` — built before this tutorial series, used as the reference implementation. Each tutorial wraps the corresponding source file with TL;DR + walkthrough + concept check structure for educational use.
