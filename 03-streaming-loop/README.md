# Tutorial 03 — The Streaming Loop

## TL;DR

Tutorial 01 used `Agent` as a black box — `agent.run(prompt)` and you got streaming output. **Now we open the box.** This tutorial walks through `agent.py` (Layer 2 of `agent_basics`) and explains: the `Agent` dataclass, the `StreamState` tracker, how the SDK's `ClaudeSDKClient` is driven, what happens during streaming, what each message type means. **Reading this tutorial = understanding ~200 lines of the most important code in the framework.**

## What you'll learn

- The `Agent` `@dataclass` and all its config fields
- `StreamState` — the mutable tracker for streaming progress
- The 4 SDK message types: `StreamEvent`, `AssistantMessage`, `SystemMessage`, `ResultMessage`
- The `_build_options()` method — converting dataclass → SDK config
- The streaming loop — how `agent.run()` drives the agent end-to-end
- Lifecycle: `connect()`, `query()`, `disconnect()`, async context manager support

## Files

| File | Purpose |
|--|--|
| `example.py` | Runnable demo that exercises the streaming loop |
| `README.md` | This walkthrough |

> **The focal source — `agent.py` — lives at the project root** (`../agent.py`). Open it alongside this README — that's the 466-line file we're studying. The same `agent.py` is used by every tutorial in the series.

## Setup

This tutorial uses the **shared venv at the project root**. See the [project README](../README.md#one-time-setup-do-this-first) for one-time setup.

## Run it

```bash
cd 03-streaming-loop
python example.py
```

You'll see streaming text appear live as Claude answers. **That live appearance is what this tutorial explains.**

---

## Walkthrough — what's actually happening inside `agent.run()`

Open `agent.py` in your editor. Use the section headers below as guideposts.

### Section 1: SDK primitives (the cast of characters)

The streaming loop uses 4 SDK types:

| SDK type | Meaning | Where you see it |
|--|--|--|
| `ClaudeSDKClient` | The connection object — speaks to the backend | `self._client = ClaudeSDKClient(opts)` |
| `ClaudeAgentOptions` | All the config: model, tools, prompt, etc. | Built by `_build_options()` |
| `StreamEvent` | Mid-turn streaming chunks (text/tool deltas) | Yielded during `client.receive_messages()` |
| `AssistantMessage` | A complete assistant turn | Yielded after streaming completes |
| `SystemMessage` | A tool finished, here's the result | Yielded during agent loop |
| `ResultMessage` | Session done — metrics here | Yielded last |

### Section 2: `StreamState` (lines ~73-101)

```python
@dataclass
class StreamState:
    current_text: str = ""
    current_tool_input: str = ""
    tool_call_count: int = 0
    current_tool_name: Optional[str] = None
    current_tool_start_time: Optional[float] = None
    raw_result_data: Optional[dict] = None
    # ...sub-agent fields...
```

**Why a separate state class?** Streaming arrives in *fragments*. A 200-word answer might come as 80 small `text_delta` events. We need somewhere to accumulate them. `StreamState` is that buffer.

It also tracks "what tool is currently being called" so we can timeout-protect long-running tools (Tutorial 12 uses this).

### Section 3: The `Agent` dataclass (lines ~106-194)

The core class. Every field has a purpose:

| Field | Purpose | Used in tutorial |
|--|--|--|
| `model` | Alias or full ID | 02 |
| `allowed_tools` | Tools whitelist | 04 |
| `system_prompt` | Custom instructions appended to Claude Code's | (this) |
| `max_turns` | Safety cap on agent loop | (this) |
| `cwd` | Working directory for tool execution | 04 |
| `permission_mode` | Tool permission policy | 20 |
| `title` | Display name | (this) |
| `thinking` | Extended thinking config | 06 |
| `effort` | Reasoning effort level | 06 |
| `max_budget_usd` | Spend cap | 12 |
| `output_format` | JSON schema for structured output | 08 |
| `env` | Extra env vars | (advanced) |
| `hooks` | SDK hook callbacks | 17 |
| `mcp_servers` | Custom tool servers | 04, 09 |
| `setting_sources` | Which CC settings to load | (advanced) |

The fields with `init=False` are **populated after `run()` completes**:
- `result_message` — final metrics
- `raw_result_data` — per-model usage breakdown
- `_client` — the SDK client (internal)

### Section 4: `_build_options()` (lines ~201-250)

This is the **bridge** between the user-friendly dataclass and the SDK's strict config object.

Key transformation: `system_prompt` is a string in your code, but the SDK expects a dict:

```python
{
    "type": "preset",
    "preset": "claude_code",
    "append": self.system_prompt,
}
```

That dict means *"start with Claude Code's built-in system prompt, then append my custom text."* This preserves Claude Code's tool-use instructions while letting you customize behavior.

The method builds the `opts` dict, conditionally including optional fields, then returns `ClaudeAgentOptions(**opts)`.

### Section 5: Lifecycle methods

```python
async def cleanup(self) -> None:
    if self._client:
        await self._client.disconnect()
        # ... gc.collect() and sleeps to release async resources ...

async def __aenter__(self) -> "Agent":
    return self

async def __aexit__(self, exc_type, exc_val, exc_tb) -> bool:
    await self.cleanup()
    return False
```

The class is an **async context manager**. You can use it like:
```python
async with Agent(...) as agent:
    await agent.run("...")
# cleanup() automatically called here, even on exceptions
```

The `gc.collect()` calls in `cleanup()` look unusual — they're there because the SDK has lurking async resources that need explicit garbage collection to release.

### Section 6: `run()` — the streaming loop (the heart of the file)

The simplified mental model:

```python
async def run(self, prompt: str):
    # 1. Build SDK options from dataclass
    options = self._build_options()

    # 2. Create + connect client
    self._client = ClaudeSDKClient(options)
    await self._client.connect()

    try:
        # 3. Send the prompt
        await self._client.query(prompt)

        # 4. Iterate over messages as they arrive
        state = StreamState()
        async for raw_message in self._client._query.receive_messages():
            message = parse_message(raw_message)

            if isinstance(message, StreamEvent):
                # A streaming chunk arrived
                self._handle_stream_event(message, state)

            elif isinstance(message, AssistantMessage):
                # A complete turn finished
                self._handle_assistant_message(message, state)

            elif isinstance(message, SystemMessage):
                # A tool finished
                self._handle_system_message(message, state)

            elif isinstance(message, ResultMessage):
                # Session done — save metrics and break
                self.result_message = message
                self.raw_result_data = state.raw_result_data
                break

    finally:
        # 5. Always clean up, even on errors
        await self.cleanup()
```

This is **the same loop pattern** you saw in the `mcp/` series — just generalized over more message types.

### Section 7: Stream event handling (the typewriter effect)

Inside `_handle_stream_event`, the code branches on event type:

```python
if event.type == "content_block_start":
    block = event.content_block
    if block.type == "text":
        # Text block starting — nothing to print yet
        pass
    elif block.type == "tool_use":
        # Tool call beginning — show name
        print(f"\n🔧 {block.name}(", end="", flush=True)
        state.current_tool_name = block.name

elif event.type == "content_block_delta":
    delta = event.delta
    if delta.type == "text_delta":
        # ✨ The typewriter effect — print each text chunk live
        print(delta.text, end="", flush=True)
        state.current_text += delta.text
    elif delta.type == "input_json_delta":
        # Tool args streaming in as JSON characters
        print(delta.partial_json, end="", flush=True)
        state.current_tool_input += delta.partial_json

elif event.type == "content_block_stop":
    # End of text block / tool input — close brackets if needed
    ...
```

**That `print(delta.text, end="", flush=True)`** is what creates the live typewriter effect. Same trick as `mcp/05-streaming-responses/`.

---

## Why this design matters

The `Agent` class is the **foundation** that every other layer builds on. Subsequent tutorials extend it through:

| Pattern | Used in |
|--|--|
| **Subclassing** (override behavior) | `PlanningAgent`, `ReasoningAgent`, `StructuredAgent` |
| **Composition** (wrap inside higher-level class) | `MultiAgent`, `MemoryStore`-backed agents |
| **Hooks** (inject pre/post processing) | `PermissionAgent`, `TimeoutAgent` |
| **Configuration** (just set fields) | Most production usage |

By understanding this one file deeply, **the next 19 tutorials become obvious** — they're all variations on this theme.

## Concept check

- [ ] What does `_build_options()` convert?
- [ ] Why is `system_prompt` wrapped in a dict by the SDK?
- [ ] What's the difference between `StreamEvent` and `AssistantMessage`?
- [ ] When is `result_message` populated?
- [ ] What's the print trick that makes streaming "look live"?
- [ ] Why does `cleanup()` call `gc.collect()`?

(Answers: 1 = our user-friendly `Agent` dataclass fields → the SDK's `ClaudeAgentOptions`. 2 = SDK convention; the dict lets you append to Claude Code's base prompt. 3 = `StreamEvent` is mid-turn fragments; `AssistantMessage` is a complete turn. 4 = after the agent loop sees `ResultMessage`. 5 = `print(delta.text, end="", flush=True)`. 6 = SDK has async resources with reference cycles that need explicit GC to release.)

## What's next

Tutorial 04 — Custom tools. Now that you understand the loop, we'll add tools the agent can call. You'll define your own MCP-style tools and watch the agent invoke them.
