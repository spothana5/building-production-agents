"""
Raw JSON Output Mode — Machine-Readable Agent Output
======================================================

WHAT THIS DOES:
  Adds a second output mode to the agent. Instead of only pretty-printed
  text for humans, the agent can also emit raw JSON objects — one per line.

WHY TWO MODES:
  ┌─────────────┬─────────────────┬────────────────────────────────────┐
  │ Mode        │ Audience        │ Use case                           │
  ├─────────────┼─────────────────┼────────────────────────────────────┤
  │ "pretty"    │ Human at a      │ Watch the agent work in real time: │
  │             │ terminal        │ see tool calls, streaming text     │
  ├─────────────┼─────────────────┼────────────────────────────────────┤
  │ "raw-json"  │ Script, pipe,   │ Parse output programmatically:     │
  │             │ another process │ pipe to jq, feed to dashboard      │
  └─────────────┴─────────────────┴────────────────────────────────────┘

  This matches the format of: claude --verbose --output-format stream-json

HOW IT WORKS — stream_event filtering:
  The SDK sends 4 message types. In raw-json mode, we SKIP one of them:

  ┌──────────────────┬─────────────┬───────────────────────────────────┐
  │ Message type     │ Emitted?    │ Why                               │
  ├──────────────────┼─────────────┼───────────────────────────────────┤
  │ stream_event     │ SKIPPED ❌  │ Partial updates (character-by-    │
  │                  │             │ character text, tool input chunks) │
  │                  │             │ Too noisy for machine consumption. │
  │                  │             │ The complete data is in the next   │
  │                  │             │ assistant message anyway.          │
  ├──────────────────┼─────────────┼───────────────────────────────────┤
  │ assistant        │ YES ✅      │ Complete assistant turn with all   │
  │                  │             │ text and tool calls assembled.     │
  ├──────────────────┼─────────────┼───────────────────────────────────┤
  │ system           │ YES ✅      │ Tool results — what each tool      │
  │                  │             │ returned after execution.          │
  ├──────────────────┼─────────────┼───────────────────────────────────┤
  │ result           │ YES ✅      │ Final metrics: cost, tokens, turns │
  └──────────────────┴─────────────┴───────────────────────────────────┘

DESIGN DECISIONS:
  - We skip stream_events because they're redundant with AssistantMessage.
    A consumer parsing JSON lines doesn't need character-by-character text.
    They get the complete assembled message in the "assistant" type.
  - Each output line is a single complete JSON object (JSONL format).
    This means you can process lines independently — no parsing state needed.
  - We still capture the ResultMessage for metrics, even in raw-json mode.

HOW THIS CONNECTS TO agent.py:
  DualModeAgent inherits from Agent. For "pretty" mode, it calls
  super().run() (the base Agent's streaming loop). For "raw-json" mode,
  it uses its own _run_raw_json() with the filter logic.
"""

import json
from dataclasses import dataclass

# ─── SDK Imports ───
from claude_agent_sdk import ClaudeSDKClient
from claude_agent_sdk.types import (
    AssistantMessage,
    SystemMessage,
    ResultMessage,
    StreamEvent,
)

# ─── Our imports ───
import Agent, StreamState
import resolve_model


# ─── DualModeAgent: supports both pretty and raw-json ───

@dataclass
class DualModeAgent(Agent):
    """
    Agent that supports both pretty and raw-json output modes.

    Extends Agent with a `mode` parameter on run().

    Example — Human-readable (default):
        agent = DualModeAgent(model="sonnet", allowed_tools=["Read"])
        await agent.run("Hello")
        # Output: formatted headers, streaming text, tool calls, metrics

    Example — Machine-readable:
        agent = DualModeAgent(model="sonnet", allowed_tools=["Read"])
        await agent.run("Hello", mode="raw-json")
        # Output (each line is a JSON object):
        #   {"type": "assistant", "content": [...], ...}
        #   {"type": "system", "subtype": "tool_result", ...}
        #   {"type": "result", "total_cost_usd": 0.01, ...}

    HOW MODE DISPATCH WORKS:
    - mode="pretty" → calls super().run() (the base Agent's loop)
    - mode="raw-json" → calls self._run_raw_json() (filter loop)
    """

    # ─────────────────────────────────────────────
    # MODE DISPATCH
    # ─────────────────────────────────────────────

    async def run(self, prompt: str, mode: str = "pretty") -> None:
        """
        Run with a selectable output mode.

        Args:
            prompt: The user prompt to send to Claude
            mode: Output format — "pretty" for humans, "raw-json" for machines

        Raises:
            ValueError: If mode is not "pretty" or "raw-json"
        """
        if mode == "pretty":
            await super().run(prompt)           # ← Delegate to Agent.run()
        elif mode == "raw-json":
            await self._run_raw_json(prompt)    # ← Our filtered loop
        else:
            raise ValueError(f"Invalid mode: {mode}. Use 'pretty' or 'raw-json'")

    # ─────────────────────────────────────────────
    # RAW JSON STREAMING LOOP
    # ─────────────────────────────────────────────
    # This is a simplified version of Agent.run() that:
    # - Skips stream_event messages (partial updates)
    # - Outputs complete messages as raw JSON lines
    # - Still captures ResultMessage for metrics

    async def _run_raw_json(self, prompt: str) -> None:
        """
        Run the agent in raw JSON mode.

        Outputs complete JSON objects only (filters out stream_events).
        Each line of stdout is a valid JSON object:

            {"type": "assistant", "content": [...], "model": "...", ...}
            {"type": "system", "subtype": "tool_result", "data": {...}}
            {"type": "result", "total_cost_usd": 0.01, "num_turns": 5, ...}

        KEY CONCEPT: Why filter stream_events?
        stream_events contain partial text deltas and tool input chunks.
        They're meant for real-time display (pretty mode). A machine
        consumer parsing JSON lines just needs the complete assembled
        messages — those arrive as "assistant" type messages.
        """
        # ── Step 1: Initialize (same as Agent) ──
        options = self._build_options()
        self._client = ClaudeSDKClient(options)
        await self._client.connect()

        try:
            # ── Step 2: Send prompt ──
            await self._client.query(prompt)

            # ── Step 3: Stream messages with filtering ──
            if self._client._query:
                async for raw_msg in self._client._query.receive_messages():
                    msg_type = raw_msg.get("type")

                    # ── Filter: skip stream_events ──
                    # stream_events are partial updates (text deltas, tool
                    # input JSON chunks). We don't need them in raw mode —
                    # the complete data arrives in "assistant" messages.
                    if msg_type != "stream_event":
                        print(json.dumps(raw_msg), flush=True)  # ← One JSON object per line

                    # ── Capture result for metrics ──
                    # Even in raw mode, we store the ResultMessage so
                    # the caller can access agent.result_message after run().
                    if msg_type == "result":
                        from claude_agent_sdk._internal.message_parser import parse_message
                        msg = parse_message(raw_msg)
                        if isinstance(msg, ResultMessage):
                            self.result_message = msg       # ← Store for caller access
                            self.raw_result_data = raw_msg  # ← Raw dict with per-model data
                        return  # ← Done! Result is always the last message.

        finally:
            # ── Step 4: Cleanup (always runs) ──
            await self.cleanup()
