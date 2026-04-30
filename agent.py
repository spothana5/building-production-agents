"""
Layer 2: Core Agent — The Foundation
=====================================

WHAT THIS DOES:
  This is the minimal working agent. It accepts a prompt, streams Claude's
  response in real time, and returns metrics. Everything else builds on this.

THE SDK PRIMITIVES WE USE:
  ┌─────────────────────┬──────────────────────────────────────────────┐
  │ ClaudeSDKClient     │ The connection object. You create it with    │
  │                     │ options, call connect(), then query().       │
  ├─────────────────────┼──────────────────────────────────────────────┤
  │ ClaudeAgentOptions  │ Config dict: model, tools, system prompt,   │
  │                     │ permissions, max turns, etc.                 │
  ├─────────────────────┼──────────────────────────────────────────────┤
  │ parse_message()     │ Converts raw dict → typed Python object     │
  │                     │ (StreamEvent, AssistantMessage, etc.)        │
  └─────────────────────┴──────────────────────────────────────────────┘

THE STREAMING LOOP (mental model):
  1. client = ClaudeSDKClient(options)
  2. await client.connect()          ← opens connection to backend
  3. await client.query(prompt)      ← sends your prompt, starts agent loop
  4. async for msg in receive():     ← messages flow back to you
       StreamEvent → real-time text/tool chunks
       AssistantMessage → complete turn
       SystemMessage → tool results
       ResultMessage → done! metrics here
  5. await client.disconnect()       ← cleanup

WHAT EACH MESSAGE TYPE MEANS:
  - StreamEvent: Claude is typing. You get character-by-character text and
    tool input JSON being built incrementally. The event dict has:
      {"type": "content_block_start|delta|stop", ...}
  - AssistantMessage: Claude finished one turn. Contains TextBlock and
    ToolUseBlock objects. After streaming a turn's events, you get this.
  - SystemMessage: A tool finished executing. Contains the result or error.
  - ResultMessage: The session is done. Contains cost, tokens, turn count.

DESIGN DECISIONS:
  - We use a dataclass (not a class) because it's declarative — you see
    all config fields at a glance. No hidden __init__ logic.
  - The run() method is async because the SDK is async-native.
  - We support async context manager (async with Agent(...) as a:) for
    guaranteed cleanup even if exceptions occur.
"""

import asyncio
import json
import time
from dataclasses import dataclass, field
from typing import Any, Optional

from claude_agent_sdk import ClaudeSDKClient
from claude_agent_sdk.types import (
    ClaudeAgentOptions,
    StreamEvent,
    AssistantMessage,
    SystemMessage,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)

from models import resolve_model


# ─── StreamState: tracks what's happening during streaming ───
# This is a mutable container that the streaming loop updates as
# messages arrive. It tracks text being built, tool calls in flight, etc.

@dataclass
class StreamState:
    """
    Mutable state tracker for the streaming loop.

    As messages arrive from the SDK, we update this state to track:
    - What text has been generated so far
    - What tool input JSON is being built
    - How many tool calls have happened
    - The raw result data (for metrics)

    WHY A SEPARATE CLASS:
    The streaming loop needs to track state across many messages.
    Rather than using a bag of local variables, we group them here
    so they're easy to pass around and inspect.
    """
    current_text: str = ""
    current_tool_input: str = ""
    tool_call_count: int = 0
    current_tool_name: Optional[str] = None
    current_tool_start_time: Optional[float] = None  # For timeout tracking
    raw_result_data: Optional[dict[str, Any]] = None

    # Sub-agent tracking (used by subagent_hooks.py)
    active_subagent_id: Optional[str] = None
    subagent_tool_call_count: int = 0
    subagent_text: str = ""
    subagent_tool_input: str = ""
    subagent_tool_name: Optional[str] = None


# ─── The Core Agent ───

@dataclass
class Agent:
    """
    Core agent: accepts a prompt, streams Claude's response, returns metrics.

    This is the FOUNDATION. Every other layer (planning, memory, tools, etc.)
    builds on top of this by either:
      - Subclassing Agent and overriding methods
      - Composing Agent inside a higher-level class
      - Wrapping Agent.run() with pre/post processing

    Example:
        agent = Agent(
            model="sonnet",
            allowed_tools=["Read", "Bash"],
            system_prompt="You are a helpful assistant.",
        )
        await agent.run("List files in /tmp")
        print(f"Cost: ${agent.result_message.total_cost_usd}")
    """

    # ── User-facing configuration ──

    model: str = "sonnet"
    """Model alias or full ID. See models.py for alias list."""

    allowed_tools: list[str] = field(default_factory=list)
    """Tools Claude can call: Read, Write, Edit, Bash, Glob, Grep, etc.
    Empty = chat only (no tool use)."""

    system_prompt: Optional[str] = None
    """Your instructions, appended to Claude Code's built-in prompt.
    None = use Claude Code defaults with no additions."""

    max_turns: int = 100
    """Max conversation turns. Each assistant message = 1 turn."""

    cwd: Optional[str] = None
    """Working directory for tool execution. None = process cwd."""

    permission_mode: str = "default"
    """Tool permission policy:
    "default" = ask user each time
    "acceptEdits" = auto-approve file edits
    "bypassPermissions" = approve all (be careful!)"""

    title: str = "AGENT"
    """Display name in output headers."""

    # ── Advanced SDK options (added in later steps) ──

    thinking: Optional[dict] = None
    """Extended thinking config: {"type": "adaptive"} or
    {"type": "enabled", "budget_tokens": N} or {"type": "disabled"}"""

    effort: Optional[str] = None
    """Reasoning effort: "low", "medium", "high", "max"."""

    max_budget_usd: Optional[float] = None
    """Spending cap in USD. Agent stops when budget exceeded."""

    output_format: Optional[dict[str, Any]] = None
    """JSON schema for structured output (set in Layer 7)."""

    env: dict[str, str] = field(default_factory=dict)
    """Extra environment variables for the agent process."""

    hooks: Optional[dict] = None
    """SDK hook config: {"PreToolUse": [...], "PostToolUse": [...], ...}"""

    mcp_servers: Optional[dict[str, Any]] = None
    """MCP server configuration for custom tools."""

    setting_sources: Optional[list[str]] = None
    """Which Claude Code settings to load: ["user", "project", "local"].
    None = fully isolated (no settings files loaded)."""

    # ── Result state (populated after run()) ──

    result_message: Optional[ResultMessage] = field(default=None, init=False)
    """Final metrics: cost, turns, tokens, duration. Set after run()."""

    raw_result_data: Optional[dict[str, Any]] = field(default=None, init=False)
    """Raw result dict with per-model usage breakdown."""

    # ── Internal state ──

    _client: Optional[ClaudeSDKClient] = field(default=None, init=False)

    # ─────────────────────────────────────────────
    # OPTIONS BUILDER
    # ─────────────────────────────────────────────
    # This method is the BRIDGE between our friendly dataclass fields
    # and the SDK's ClaudeAgentOptions constructor.

    def _build_options(self) -> ClaudeAgentOptions:
        """
        Convert our dataclass fields → ClaudeAgentOptions.

        KEY CONCEPT: system_prompt format
        The SDK expects system_prompt as a dict:
          {"type": "preset", "preset": "claude_code", "append": "your text"}
        This means: use Claude Code's built-in prompt as a base, then
        append your custom instructions. A plain string is NOT accepted
        directly — we must wrap it in this dict format.
        """
        # Build system prompt config
        system_prompt_config = None
        if self.system_prompt:
            system_prompt_config = {
                "type": "preset",
                "preset": "claude_code",
                "append": self.system_prompt,
            }

        # Core options (always present)
        opts: dict[str, Any] = {
            "model": resolve_model(self.model),
            "allowed_tools": self.allowed_tools,
            "permission_mode": self.permission_mode,
            "max_turns": self.max_turns,
            "system_prompt": system_prompt_config,
            "include_partial_messages": True,  # Required for StreamEvent delivery
            "env": self.env,
        }

        # Conditional options (only set if user specified them)
        if self.cwd:
            opts["cwd"] = self.cwd
        if self.thinking is not None:
            opts["thinking"] = self.thinking
        if self.effort is not None:
            opts["effort"] = self.effort
        if self.max_budget_usd is not None:
            opts["max_budget_usd"] = self.max_budget_usd
        if self.output_format is not None:
            opts["output_format"] = self.output_format
        if self.hooks is not None:
            opts["hooks"] = self.hooks
        if self.mcp_servers is not None:
            opts["mcp_servers"] = self.mcp_servers
        if self.setting_sources is not None:
            opts["setting_sources"] = self.setting_sources

        return ClaudeAgentOptions(**opts)

    # ─────────────────────────────────────────────
    # LIFECYCLE MANAGEMENT
    # ─────────────────────────────────────────────

    async def cleanup(self) -> None:
        """Disconnect the SDK client and free resources.

        Safe to call multiple times. Called automatically by __aexit__.
        The SDK's disconnect() handles closing transport + task groups.
        """
        if self._client:
            try:
                await self._client.disconnect()
            except Exception:
                pass
            finally:
                self._client = None

    async def __aenter__(self) -> "Agent":
        """Support: async with Agent(...) as agent:"""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> bool:
        """Guarantee cleanup even on exceptions."""
        await self.cleanup()
        return False  # Don't suppress exceptions

    # ─────────────────────────────────────────────
    # THE STREAMING LOOP
    # ─────────────────────────────────────────────
    # This is the heart of the agent. Everything below here is about
    # receiving messages from the SDK and turning them into output.

    async def run(self, prompt: str) -> None:
        """
        Run the agent. Streams output to stdout.

        LIFECYCLE:
          build_options → create client → connect → query → stream → cleanup

        The stream yields 4 message types in this order:
          1. StreamEvent (many): real-time text/tool chunks
          2. AssistantMessage (one per turn): complete assistant response
          3. SystemMessage (one per tool): tool execution results
          4. ResultMessage (one, final): cost/token/turn metrics
        Then back to 1 if more turns needed, or done after ResultMessage.
        """
        # ── Initialize ──
        options = self._build_options()
        self._client = ClaudeSDKClient(options)
        await self._client.connect()

        # Header
        model_id = resolve_model(self.model)
        print("=" * 60)
        print(f"  {self.title}  |  model: {model_id}")
        print("=" * 60)
        print(f"\n  Prompt: {prompt}\n")
        print("-" * 60)

        state = StreamState()

        try:
            # ── Send prompt ──
            # This starts the agent loop inside the SDK backend.
            # Claude reads the prompt, decides to respond or call tools,
            # and the results stream back to us.
            await self._client.query(prompt)

            # ── Stream messages ──
            if self._client._query:
                from claude_agent_sdk._internal.message_parser import parse_message

                async for raw_msg in self._client._query.receive_messages():
                    # Parse raw dict → typed object
                    msg = parse_message(raw_msg)

                    # Capture raw result data (for per-model metrics)
                    if raw_msg.get("type") == "result":
                        state.raw_result_data = raw_msg

                    # Dispatch to handler by message type
                    if isinstance(msg, StreamEvent):
                        self._handle_stream_event(msg, state)
                    elif isinstance(msg, AssistantMessage):
                        self._handle_assistant_message(msg, state)
                    elif isinstance(msg, SystemMessage):
                        self._handle_system_message(msg)
                    elif isinstance(msg, ResultMessage):
                        self._handle_result_message(msg, state)
                        return  # Done!

        finally:
            await self.cleanup()

    # ─────────────────────────────────────────────
    # MESSAGE HANDLERS
    # ─────────────────────────────────────────────
    # Each method handles one message type. This separation makes it
    # easy to override individual handlers in subclasses.

    def _handle_stream_event(self, msg: StreamEvent, state: StreamState) -> None:
        """
        Handle real-time streaming events.

        StreamEvents have an `event` dict with a `type` field:
        - "content_block_start": a new block begins (text or tool_use)
        - "content_block_delta": a chunk of content arrives
        - "content_block_stop": the block is complete

        For text blocks, we print each character as it arrives.
        For tool blocks, we buffer the JSON input and format it on completion.
        """
        event = msg.event
        event_type = event.get("type")

        if event_type == "content_block_start":
            block = event.get("content_block", {})
            block_type = block.get("type")

            if block_type == "tool_use":
                state.tool_call_count += 1
                state.current_tool_name = block.get("name", "unknown")
                print(f"\n  Tool #{state.tool_call_count}: {state.current_tool_name}")
                print("  Input: ", end="", flush=True)
                state.current_tool_input = ""

            elif block_type == "text":
                print("\n  Response:")
                state.current_text = ""

        elif event_type == "content_block_delta":
            delta = event.get("delta", {})
            delta_type = delta.get("type")

            if delta_type == "text_delta":
                # Print text character-by-character as it arrives
                text = delta.get("text", "")
                print(text, end="", flush=True)
                state.current_text += text

            elif delta_type == "input_json_delta":
                # Buffer tool input JSON (arrives in chunks)
                chunk = delta.get("partial_json", "")
                state.current_tool_input += chunk

        elif event_type == "content_block_stop":
            if state.current_tool_input:
                # Format and print the complete tool input JSON
                try:
                    parsed = json.loads(state.current_tool_input)
                    print(json.dumps(parsed, indent=2))
                except json.JSONDecodeError:
                    print(state.current_tool_input)
                state.current_tool_input = ""
                state.current_tool_name = None
                print()
            elif state.current_text:
                print()
                state.current_text = ""

    def _handle_assistant_message(self, msg: AssistantMessage, state: StreamState) -> None:
        """
        Handle a complete assistant message (one full turn).

        After all StreamEvents for a turn, the SDK sends the complete
        AssistantMessage with all blocks assembled. We print a summary.
        """
        text_count = sum(1 for b in msg.content if isinstance(b, TextBlock))
        tool_count = sum(1 for b in msg.content if isinstance(b, ToolUseBlock))
        print(f"\n  [Turn complete: {text_count} text, {tool_count} tool calls]")

    def _handle_system_message(self, msg: SystemMessage) -> None:
        """
        Handle system messages (primarily tool results).

        When Claude calls a tool, the SDK executes it and sends back
        a SystemMessage with subtype "tool_result". The data dict contains:
          - content: the tool's output
          - is_error: whether the tool failed
          - tool_use_id: which tool call this is a result for
        """
        if msg.subtype == "tool_result":
            content = msg.data.get("content", "")
            is_error = msg.data.get("is_error", False)
            label = "ERROR" if is_error else "Result"
            preview = str(content)[:200]
            if len(str(content)) > 200:
                preview += "..."
            print(f"  {label}: {preview}")

    def _handle_result_message(self, msg: ResultMessage, state: StreamState) -> None:
        """
        Handle the final result message with metrics.

        This is always the LAST message in the stream. It tells us:
          - total_cost_usd: how much this session cost
          - num_turns: how many assistant turns happened
          - duration_ms: total wall-clock time
          - usage: token counts (input, output, cache)
        """
        self.result_message = msg
        self.raw_result_data = state.raw_result_data

        print("\n" + "=" * 60)
        print("  RESULTS")
        print("=" * 60)
        print(f"  Cost:     ${msg.total_cost_usd:.6f}")
        print(f"  Turns:    {msg.num_turns}")
        print(f"  Duration: {msg.duration_ms / 1000:.1f}s")
        if msg.usage:
            inp = msg.usage.get("input_tokens", 0)
            out = msg.usage.get("output_tokens", 0)
            print(f"  Tokens:   input={inp}, output={out}")
        print("=" * 60)
