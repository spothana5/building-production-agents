# Tutorial 02 — Model Resolution

## TL;DR

The `Agent` from Tutorial 01 accepted `model="sonnet"`. But the SDK expects `"claude-sonnet-4-6"`. **`resolve_model()` is the bridge** — a pure function (no API calls, no I/O) that translates aliases into full model IDs. It also handles context-window suffixes like `[1m]`. ~80 lines of Python; no dependencies.

## What you'll learn

- The `MODEL_CATALOG` dict — aliases → full IDs
- The `resolve_model()` function and its three-step algorithm
- How to support context-window suffixes (`sonnet[1m]`)
- Why aliases are a *separate layer* from the agent

## Files

| File | Purpose |
|--|--|
| `example.py` | Demonstrates `resolve_model` on every input shape |
| `README.md` | This walkthrough |

> **The focal source — `models.py` — lives at the project root** (`../models.py`). Open it alongside this README; it's the file we're studying. ~80 lines, pure stdlib.

## Run it

```bash
cd 02-model-resolution
python example.py
```

Expected output:
```
THE CATALOG:
  'opus'      → 'claude-opus-4-6'
  'sonnet'    → 'claude-sonnet-4-6'
  'haiku'     → 'claude-haiku-4-5-20251001'

RESOLUTION EXAMPLES:
  Plain alias                    'sonnet'                            →  'claude-sonnet-4-6'
  Different alias                'opus'                              →  'claude-opus-4-6'
  Yet another alias              'haiku'                             →  'claude-haiku-4-5-20251001'
  Alias with suffix              'sonnet[1m]'                        →  'claude-sonnet-4-6[1m]'
  Different alias with suffix    'opus[1m]'                          →  'claude-opus-4-6[1m]'
  Full model ID (passthrough)    'claude-sonnet-4-6'                 ≡  'claude-sonnet-4-6'
  Full ID with suffix            'claude-opus-4-6[1m]'               ≡  'claude-opus-4-6[1m]'
  Unknown string (fallback)      'gpt-4'                             ≡  'gpt-4'
  Whitespace handling            '  sonnet  '                        →  'claude-sonnet-4-6'
  Case-insensitive               'SONNET'                            →  'claude-sonnet-4-6'
```

The `→` arrow means "transformed"; `≡` means "passthrough" (unchanged).

## Walkthrough — the 3-step algorithm

Open `models.py` and trace `resolve_model("sonnet[1m]")`:

### Step 1 — Detect and strip the suffix
```python
suffix = ""
if model.endswith("]"):
    bracket_idx = model.rfind("[")
    if bracket_idx != -1:
        suffix = model[bracket_idx:]   # "[1m]"
        model  = model[:bracket_idx]   # "sonnet"
```

We split `sonnet[1m]` into base `sonnet` and suffix `[1m]`. The base is what we look up; the suffix gets re-attached at the end.

### Step 2 — Look up the base alias
```python
resolved = MODEL_CATALOG.get(model.lower(), model)
```

`"sonnet".lower()` is `"sonnet"`, found in catalog → `"claude-sonnet-4-6"`.
If the alias isn't in the catalog (e.g., `"gpt-4"`), `dict.get(key, default)` returns the *original* string. Pass-through behavior.

### Step 3 — Re-attach the suffix
```python
return resolved + suffix
```

`"claude-sonnet-4-6" + "[1m]"` → `"claude-sonnet-4-6[1m]"`. Done.

## Why is this its own layer?

This file exports just two names:
- `MODEL_CATALOG` (a dict)
- `resolve_model()` (a function)

That's it. **It has no dependencies on anything else** — no SDK imports, no agent logic, no async. It's pure data + pure logic.

This means:
- ✅ You can unit-test it without spinning up an agent
- ✅ Adding a new model = adding one line to the dict
- ✅ Adding multi-provider support (Anthropic / Bedrock / Vertex) = changing this file alone
- ✅ Other layers can import this without circular dependencies

**That's good architecture in a nutshell:** small, focused modules with no hidden dependencies.

## Comparison to claude-gen-agent

The real `claude-gen-agent` uses a **2D catalog**:

```python
MODEL_CATALOG = {
    "sonnet": {
        "anthropic": "claude-sonnet-4-6",
        "bedrock":   "anthropic.claude-sonnet-4-6",
        "vertex":    "claude-sonnet-4-6",
    },
    ...
}
```

Tutorial 16 (multi-provider) extends this layer to that shape. For now, the 1D catalog is simpler and gets the concept across.

## Concept check

- [ ] What does `resolve_model("opus")` return?
- [ ] What does `resolve_model("opus[1m]")` return?
- [ ] What happens with an unknown alias like `"gpt-4"`?
- [ ] Why is the lookup `.lower()`-cased?
- [ ] Why is the catalog separate from the `Agent` dataclass?

(Answers: 1 = `"claude-opus-4-6"`. 2 = `"claude-opus-4-6[1m]"`. 3 = passthrough — returns `"gpt-4"` unchanged. 4 = case-insensitive matching. 5 = it's used by every other layer; isolated for testability and extension.)

## What's next

Tutorial 03 — The streaming loop. Open `agent.py` and see how `agent.run()` actually works under the hood. Streaming events, message types, the whole inner loop.
