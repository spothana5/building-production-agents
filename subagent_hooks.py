"""
Subagent Lifecycle Hooks (SubagentStart / SubagentStop)
========================================================

WHAT THIS DOES:
  Registers SDK hooks that fire when sub-agents start and stop, enabling:
  - Tracking which sub-agents ran and how long they took
  - Visually nesting sub-agent output with ┃ prefix
  - Logging sub-agent lifecycle events

HOW SDK SUB-AGENTS WORK:
  When the SDK's agent loop decides to delegate work to a sub-agent,
  it fires this sequence:

    Parent Agent                     Sub-Agent
    ────────────                     ─────────
    1. SubagentStart hook fires  →   (created)
    2. Sub-agent runs...             Reads files, calls tools...
       Messages have                 ← messages flow back
       parent_tool_use_id set        with parent_tool_use_id
    3. SubagentStop hook fires   →   (done)

  The parent_tool_use_id field is how we tell sub-agent messages apart
  from parent messages. If a StreamEvent has parent_tool_use_id set,
  it came from a sub-agent.

WHAT THE HOOKS RECEIVE:
  Both hooks get an input_data dict with:
    - agent_id: unique identifier for this sub-agent instance
    - agent_type: what kind of sub-agent (e.g. "Explore", "Plan")

VISUAL NESTING (the ┃ prefix):
  Sub-agent output is indented with "   ┃ " to show nesting:

    Tool #1: Read                    ← parent agent
    Input: {"file_path": "..."}

       ┃ Tool: Grep                  ← sub-agent (indented)
       ┃ Input: {"pattern": "..."}
       ┃ Response: Found 5 matches

    Tool #2: Write                   ← back to parent

WHY SEPARATE FROM AGENT:
  Not all agents use sub-agents. The hooks and visual nesting add
  complexity (detecting parent_tool_use_id, routing to different
  handlers, tracking timing). Keeping it separate lets you opt in
  only when your agent actually delegates to sub-agents.

HOW THIS CONNECTS TO agent.py:
  SubagentTrackingAgent inherits from Agent. It overrides:
  - _build_options() to register SubagentStart/SubagentStop hooks
  - _handle_stream_event() to detect and route sub-agent messages
  Adds _handle_subagent_stream_event() for the ┃-prefixed output.
"""

import json
import time
from dataclasses import dataclass, field
from typing import Any, Optional

# ─── SDK Imports ───
from claude_agent_sdk.types import (
    HookMatcher,       # Wraps hook callbacks for the SDK
    StreamEvent,       # Real-time partial updates
    AssistantMessage,  # Complete assistant turn
    TextBlock,         # Text content block
    ToolUseBlock,      # Tool call block
)

# ─── Our imports ───
import Agent, StreamState


# ─── SubagentTrackingAgent: hooks + visual nesting ───

@dataclass
class SubagentTrackingAgent(Agent):
    """
    Agent with sub-agent lifecycle tracking and visual nesting.

    Registers SubagentStart and SubagentStop hooks, times sub-agent
    execution, and indents sub-agent output with ┃ prefix.

    Example:
        agent = SubagentTrackingAgent(
            model="sonnet",
            allowed_tools=["Read", "Agent"],
            agents={
                "researcher": {
                    "model": "haiku",
                    "tools": ["Read", "Grep"],
                    "instructions": "You research codebases.",
                }
            },
        )
        await agent.run("Analyze this project using the researcher")
        # Output shows sub-agent activity with ┃ indentation

    HOW agents={} WORKS:
    The SDK's `agents` parameter defines sub-agents that Claude can
    invoke during execution. Each key is a name, each value is a dict
    with model, tools, and instructions. The SDK handles the sub-agent
    lifecycle — we just hook into it for tracking and display.
    """

    # ─── Configuration ───

    agents: Optional[dict[str, Any]] = None
    """SDK sub-agent definitions. Dict of {name: config}:
        {"reviewer": {"model": "haiku", "tools": ["Read"], "instructions": "..."}}
    The SDK creates sub-agents from these definitions when Claude invokes them."""

    # ─── Internal tracking state ───

    _subagent_timings: dict[str, float] = field(default_factory=dict, init=False)
    """Maps agent_id → start time. Used to calculate execution duration."""

    _subagent_had_events: set = field(default_factory=set, init=False)
    """Set of parent_tool_use_ids that have sent stream events.
    Tracks which sub-agents produced visible output."""

    # ─────────────────────────────────────────────
    # OPTIONS BUILDER (override)
    # ─────────────────────────────────────────────
    # Registers SubagentStart and SubagentStop hooks, passes agents config.

    def _build_options(self):
        """
        Override to register sub-agent lifecycle hooks.

        HOW IT WORKS:
        1. Build base options from parent
        2. Create hook matchers for SubagentStart and SubagentStop
        3. Merge our hooks with any existing hooks (user-provided)
        4. Add agents config to the options

        KEY CONCEPT — HookMatcher:
        The SDK expects hooks as: {"EventName": [HookMatcher(matcher=None, hooks=[callback])]}
        matcher=None means "match all events of this type" (no filtering).
        """
        # Step 1: Build base options
        options = super()._build_options()

        # Step 2: Create our lifecycle hooks
        subagent_hooks = {
            "SubagentStart": [
                HookMatcher(matcher=None, hooks=[self._subagent_start_hook]),  # ← Fires when sub-agent begins
            ],
            "SubagentStop": [
                HookMatcher(matcher=None, hooks=[self._subagent_stop_hook]),   # ← Fires when sub-agent ends
            ],
        }

        # Step 3: Merge with existing hooks
        opts_dict = options.__dict__.copy() if hasattr(options, '__dict__') else {}
        existing_hooks = opts_dict.get("hooks") or {}
        merged_hooks = {**subagent_hooks, **existing_hooks}  # ← Our hooks + user's hooks
        opts_dict["hooks"] = merged_hooks

        # Step 4: Add agents config (sub-agent definitions)
        if self.agents:
            opts_dict["agents"] = self.agents

        from claude_agent_sdk.types import ClaudeAgentOptions
        return ClaudeAgentOptions(**opts_dict)

    # ─────────────────────────────────────────────
    # HOOK CALLBACKS
    # ─────────────────────────────────────────────
    # These are called by the SDK's hook system at sub-agent boundaries.

    async def _subagent_start_hook(
        self, input_data: dict, tool_use_id: Optional[str], context: dict
    ) -> dict:
        """
        Hook: fires when a sub-agent starts execution.

        Records the start time for duration tracking and prints a visual
        marker in the output.

        input_data contains:
          - agent_id: unique ID for this sub-agent instance
          - agent_type: kind of sub-agent ("Explore", "Plan", etc.)
        """
        agent_id = input_data.get("agent_id", "unknown")
        agent_type = input_data.get("agent_type", "unknown")

        self._subagent_timings[agent_id] = time.time()  # ← Start the clock

        print(f"\n  {'─' * 40}")
        print(f"  🤖 Sub-agent started: {agent_type} ({agent_id})")
        print(f"  {'─' * 40}")

        return {}  # ← Empty dict = proceed normally (don't modify behavior)

    async def _subagent_stop_hook(
        self, input_data: dict, tool_use_id: Optional[str], context: dict
    ) -> dict:
        """
        Hook: fires when a sub-agent finishes execution.

        Calculates execution duration from the stored start time
        and prints a completion marker.
        """
        agent_id = input_data.get("agent_id", "unknown")
        agent_type = input_data.get("agent_type", "unknown")

        # Calculate how long the sub-agent ran
        elapsed = 0.0
        if agent_id in self._subagent_timings:
            elapsed = time.time() - self._subagent_timings.pop(agent_id)  # ← Pop removes the entry

        print(f"\n  {'─' * 40}")
        print(f"  ✅ Sub-agent finished: {agent_type} ({elapsed:.1f}s)")
        print(f"  {'─' * 40}")

        return {}

    # ─────────────────────────────────────────────
    # STREAM EVENT ROUTING
    # ─────────────────────────────────────────────
    # Override to detect sub-agent messages and route them to
    # the indented handler.

    def _handle_stream_event(self, msg: StreamEvent, state: StreamState) -> None:
        """
        Override to detect and route sub-agent stream events.

        HOW WE TELL PARENT FROM SUB-AGENT:
        Sub-agent messages have parent_tool_use_id set (non-None).
        Parent messages have parent_tool_use_id as None.
        We check this attribute and route accordingly.
        """
        parent_id = getattr(msg, 'parent_tool_use_id', None)  # ← SDK sets this for sub-agents

        if parent_id:
            # ── Sub-agent message → indented handler ──
            if parent_id not in self._subagent_had_events:
                self._subagent_had_events.add(parent_id)  # ← Track that we saw events
            self._handle_subagent_stream_event(msg, state)
        else:
            # ── Parent message → normal handler (inherited from Agent) ──
            super()._handle_stream_event(msg, state)

    # ─────────────────────────────────────────────
    # SUB-AGENT STREAM EVENT HANDLER
    # ─────────────────────────────────────────────
    # Same logic as Agent._handle_stream_event() but every line
    # is prefixed with "   ┃ " for visual nesting.

    def _handle_subagent_stream_event(self, msg: StreamEvent, state: StreamState) -> None:
        """
        Handle sub-agent stream events with ┃ visual nesting.

        Same event types as the parent handler (content_block_start,
        content_block_delta, content_block_stop) but output is indented
        with "   ┃ " to show it comes from a sub-agent.
        """
        prefix = "   ┃ "  # ← The visual nesting marker
        event = msg.event
        event_type = event.get("type")

        # ── content_block_start: a new block begins ──
        if event_type == "content_block_start":
            block = event.get("content_block", {})
            block_type = block.get("type")

            if block_type == "tool_use":
                tool_name = block.get("name", "unknown")
                print(f"\n{prefix}Tool: {tool_name}")
                print(f"{prefix}Input: ", end="", flush=True)
                state.current_tool_input = ""

            elif block_type == "text":
                print(f"\n{prefix}Response:")
                state.current_text = ""

        # ── content_block_delta: a chunk arrives ──
        elif event_type == "content_block_delta":
            delta = event.get("delta", {})
            delta_type = delta.get("type")

            if delta_type == "text_delta":
                text = delta.get("text", "")
                print(text, end="", flush=True)    # ← Stream text in real time
                state.current_text += text

            elif delta_type == "input_json_delta":
                chunk = delta.get("partial_json", "")
                state.current_tool_input += chunk  # ← Buffer tool input JSON

        # ── content_block_stop: block is complete ──
        elif event_type == "content_block_stop":
            if state.current_tool_input:
                # Format and print the complete tool input JSON
                try:
                    parsed = json.loads(state.current_tool_input)
                    print(json.dumps(parsed, indent=2))
                except json.JSONDecodeError:
                    print(state.current_tool_input)  # ← Fallback: print raw
                state.current_tool_input = ""
                print()
            elif state.current_text:
                print()  # ← Newline after text block
                state.current_text = ""
