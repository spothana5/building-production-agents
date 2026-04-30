"""
Output Prefix for Multi-Agent Visual Nesting
==============================================

WHAT THIS DOES:
  Prepends a label like [REVIEWER] to every line of console output.
  When running multiple agents, each gets its own prefix so you can
  tell which agent produced which output.

BEFORE (no prefix — can't tell agents apart):
    Tool #1: Read
    Result: file contents...
    Tool #1: Grep
    Result: found 5 matches...

AFTER (with prefix — clear which agent is which):
    [REVIEWER] Tool #1: Read
    [REVIEWER] Result: file contents...
    [PLANNER] Tool #1: Grep
    [PLANNER] Result: found 5 matches...

WHY THIS MATTERS:
  When running multi-agent pipelines (AgentTeam from Layer 10),
  output from different agents interleaves on the terminal. Without
  prefixes, you can't tell which agent produced which line. This is
  especially confusing with sequential pipelines where agents run
  one after another — the boundary between them isn't visible.

HOW IT WORKS:
  We override ALL FOUR message handlers from Agent:
    _handle_stream_event      → prepend prefix to tool/response headers
    _handle_assistant_message → prepend prefix to turn summary
    _handle_system_message    → prepend prefix to tool results
    _handle_result_message    → prepend prefix to final metrics

  Each handler calls self._pfx(text) which wraps text as "[PREFIX] text".

DESIGN DECISION — Override handlers vs wrapper function:
  Option A (what we do): Override each handler to add prefix.
    + Each handler controls exactly what gets prefixed
    + No interference with streaming text (which shouldn't be prefixed mid-line)
    - Duplicates handler logic from Agent

  Option B: Wrap print() globally to add prefix.
    + Simpler — one place to change
    - Breaks streaming (partial text gets prefix on every flush)
    - Global side effect (affects other code)

  We chose Option A because streaming text (print(text, end="", flush=True))
  must NOT get prefixed mid-word — only headers and labels should.

HOW THIS CONNECTS TO agent.py:
  PrefixedAgent inherits from Agent and overrides all four _handle_*
  methods. The logic inside each handler is identical to Agent's version,
  just with self._pfx() wrapping the label strings.
"""

import json
from dataclasses import dataclass
from typing import Optional

# ─── SDK Imports ───
from claude_agent_sdk.types import (
    StreamEvent,
    AssistantMessage,
    SystemMessage,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)

# ─── Our imports ───
import Agent, StreamState
import resolve_model


# ─── PrefixedAgent: labeled output for multi-agent distinction ───

@dataclass
class PrefixedAgent(Agent):
    """
    Agent with output prefix for multi-agent visual distinction.

    Every output line is prefixed with [PREFIX] so you can tell
    which agent produced it in multi-agent pipelines.

    Example:
        agent = PrefixedAgent(
            model="sonnet",
            output_prefix="REVIEWER",
            title="CODE REVIEWER",
            allowed_tools=["Read", "Grep"],
        )
        await agent.run("Review this code")
        # Output:
        #   [REVIEWER] Tool #1: Read
        #   [REVIEWER] Input: {"file_path": "..."}
        #   [REVIEWER] Result: ...
        #   [REVIEWER] RESULTS
        #   [REVIEWER] Cost: $0.01
    """

    # ─── Configuration ───

    output_prefix: str = ""
    """Prefix string prepended to every output line as [PREFIX].
    Empty string = no prefix (behaves like regular Agent).
    Set to the agent's role name for multi-agent pipelines."""

    # ─────────────────────────────────────────────
    # PREFIX HELPER
    # ─────────────────────────────────────────────

    def _pfx(self, text: str) -> str:
        """
        Add prefix to a line of output.

        "Tool #1: Read" → "[REVIEWER] Tool #1: Read"

        Returns text unchanged if output_prefix is empty.
        """
        if self.output_prefix:
            return f"[{self.output_prefix}] {text}"
        return text

    # ─────────────────────────────────────────────
    # MESSAGE HANDLERS (overrides with prefix)
    # ─────────────────────────────────────────────
    # Same logic as Agent._handle_*, but labels/headers are prefixed.
    # Streaming text (the print(text, end="", flush=True) calls) is
    # NOT prefixed because it arrives character-by-character.

    def _handle_stream_event(self, msg: StreamEvent, state: StreamState) -> None:
        """
        Override to add prefix to tool call headers and response labels.

        Same event handling as Agent._handle_stream_event():
        - content_block_start → print prefixed header
        - content_block_delta → stream text/buffer tool input (NO prefix)
        - content_block_stop  → print formatted tool input
        """
        event = msg.event
        event_type = event.get("type")

        # ── content_block_start: a new block begins ──
        if event_type == "content_block_start":
            block = event.get("content_block", {})
            block_type = block.get("type")

            if block_type == "tool_use":
                state.tool_call_count += 1
                state.current_tool_name = block.get("name", "unknown")
                print(f"\n  {self._pfx(f'Tool #{state.tool_call_count}: {state.current_tool_name}')}")
                print(f"  {self._pfx('Input: ')}", end="", flush=True)
                state.current_tool_input = ""

            elif block_type == "text":
                print(f"\n  {self._pfx('Response:')}")
                state.current_text = ""

        # ── content_block_delta: a chunk arrives ──
        # NOTE: We do NOT prefix streaming text because it arrives
        # character by character. Prefixing each chunk would look like:
        #   [R] H[R] e[R] l[R] l[R] o  ← terrible
        elif event_type == "content_block_delta":
            delta = event.get("delta", {})
            delta_type = delta.get("type")

            if delta_type == "text_delta":
                print(delta.get("text", ""), end="", flush=True)  # ← No prefix
                state.current_text += delta.get("text", "")

            elif delta_type == "input_json_delta":
                state.current_tool_input += delta.get("partial_json", "")  # ← Buffer

        # ── content_block_stop: block is complete ──
        elif event_type == "content_block_stop":
            if state.current_tool_input:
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
        """Override to add prefix to the turn complete summary."""
        text_count = sum(1 for b in msg.content if isinstance(b, TextBlock))
        tool_count = sum(1 for b in msg.content if isinstance(b, ToolUseBlock))
        print(f"\n  {self._pfx(f'[Turn complete: {text_count} text, {tool_count} tool calls]')}")

    def _handle_system_message(self, msg: SystemMessage) -> None:
        """Override to add prefix to tool result output."""
        if msg.subtype == "tool_result":
            content = msg.data.get("content", "")
            is_error = msg.data.get("is_error", False)
            label = "ERROR" if is_error else "Result"
            preview = str(content)[:200]
            if len(str(content)) > 200:
                preview += "..."
            print(f"  {self._pfx(f'{label}: {preview}')}")

    def _handle_result_message(self, msg: ResultMessage, state: StreamState) -> None:
        """Override to add prefix to final metrics display."""
        self.result_message = msg
        self.raw_result_data = state.raw_result_data

        print(f"\n{'=' * 60}")
        print(f"  {self._pfx('RESULTS')}")
        print(f"{'=' * 60}")
        print(f"  {self._pfx(f'Cost:     ${msg.total_cost_usd:.6f}')}")
        print(f"  {self._pfx(f'Turns:    {msg.num_turns}')}")
        print(f"  {self._pfx(f'Duration: {msg.duration_ms / 1000:.1f}s')}")
        if msg.usage:
            inp = msg.usage.get("input_tokens", 0)
            out = msg.usage.get("output_tokens", 0)
            print(f"  {self._pfx(f'Tokens:   input={inp}, output={out}')}")
        print(f"{'=' * 60}")
