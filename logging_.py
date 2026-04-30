"""
Layer 9: Session Logging & Debugging
=====================================

WHAT THIS DOES:
  Records everything the agent does into a structured JSONL log file.
  Each line is a JSON object representing one event (prompt, response,
  tool call, result, etc.). This enables:
    - Post-mortem debugging ("what did the agent do?")
    - Cost tracking across sessions
    - Audit trails
    - Replaying sessions for analysis

WHY JSONL (not plain text logs):
  JSONL (JSON Lines) is one JSON object per line. Benefits:
  - Machine-parseable: scripts can process logs programmatically
  - Appendable: just add a line, no need to parse/rewrite the file
  - Compatible with Claude Code's own logging format
  - Easy to grep/filter with jq or Python

FORMAT:
  Each log entry looks like:
  {"type": "user_message", "content": "...", "timestamp": "...", "session_id": "..."}
  {"type": "assistant_message", "content": [...], "model": "...", "timestamp": "..."}
  {"type": "tool_call", "tool": "Read", "input": {...}, "timestamp": "..."}
  {"type": "tool_result", "tool": "Read", "output": "...", "timestamp": "..."}
  {"type": "result", "cost_usd": 0.01, "turns": 5, "timestamp": "..."}

HOW IT INTEGRATES WITH THE SDK:
  The SDK has a hook system (PreToolUse, PostToolUse events). We register
  hooks that log tool calls. For messages, we override the Agent's
  message handlers to log before displaying.

DESIGN DECISION — Hooks vs Handler Override:
  We use BOTH:
  - SDK hooks for tool calls (they fire at the right time automatically)
  - Handler overrides for messages (because we need the parsed content)

CONNECTS TO NEXT STEP:
  Logging records what ONE agent does. Layer 10 (multi-agent) orchestrates
  MULTIPLE agents and needs logging to track which agent did what.
"""

import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from claude_agent_sdk.types import (
    AssistantMessage,
    ResultMessage,
    SystemMessage,
    StreamEvent,
    TextBlock,
    ToolUseBlock,
    HookMatcher,
)

from agent import Agent, StreamState


class SessionLogger:
    """
    JSONL session logger for agent activity.

    Writes structured log entries to a file, one JSON object per line.

    Example:
        logger = SessionLogger("/tmp/agent_session.jsonl")

        # Log events
        logger.log("user_message", {"content": "Hello"})
        logger.log("assistant_message", {"content": "Hi there"})

        # Close when done
        logger.close()

    FILE OUTPUT:
        {"type":"user_message","content":"Hello","timestamp":"2025-...","session_id":"abc-123"}
        {"type":"assistant_message","content":"Hi there","timestamp":"2025-...","session_id":"abc-123"}
    """

    def __init__(
        self,
        log_path: str,
        session_id: Optional[str] = None,
        agent_name: Optional[str] = None,
    ):
        """
        Args:
            log_path: Path to the JSONL file (created if doesn't exist)
            session_id: Unique session identifier (auto-generated if None)
            agent_name: Name of the agent for multi-agent log filtering
        """
        self._path = Path(log_path)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(self._path, "a", encoding="utf-8")
        self._session_id = session_id or str(uuid.uuid4())
        self._agent_name = agent_name

    @property
    def session_id(self) -> str:
        return self._session_id

    def log(self, event_type: str, data: dict[str, Any]) -> None:
        """
        Write a log entry.

        Args:
            event_type: Category of event (e.g. "user_message", "tool_call")
            data: Event-specific data
        """
        entry = {
            "type": event_type,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "session_id": self._session_id,
            **data,
        }
        if self._agent_name:
            entry["agent_name"] = self._agent_name

        self._file.write(json.dumps(entry) + "\n")
        self._file.flush()

    def log_user_message(self, prompt: str) -> None:
        """Log the user's prompt."""
        self.log("user_message", {"content": prompt})

    def log_assistant_text(self, text: str) -> None:
        """Log assistant text output."""
        self.log("assistant_text", {"content": text})

    def log_tool_call(self, tool_name: str, tool_input: dict) -> None:
        """Log a tool call."""
        self.log("tool_call", {"tool": tool_name, "input": tool_input})

    def log_tool_result(
        self, tool_name: str, output: str, is_error: bool = False
    ) -> None:
        """Log a tool result."""
        self.log("tool_result", {
            "tool": tool_name,
            "output": output[:1000],  # Truncate large outputs
            "is_error": is_error,
        })

    def log_result(self, cost_usd: float, turns: int, duration_ms: int) -> None:
        """Log the final session result."""
        self.log("result", {
            "cost_usd": cost_usd,
            "turns": turns,
            "duration_ms": duration_ms,
        })

    def close(self) -> None:
        """Flush and close the log file."""
        if self._file and not self._file.closed:
            self._file.flush()
            self._file.close()


@dataclass
class LoggedAgent(Agent):
    """
    Agent with automatic JSONL session logging.

    Extends Agent to log all events (prompts, responses, tool calls,
    results) to a JSONL file.

    Example:
        agent = LoggedAgent(
            model="sonnet",
            allowed_tools=["Read", "Bash"],
            log_path="/tmp/my_session.jsonl",
        )
        await agent.run("Analyze this codebase")
        # Check /tmp/my_session.jsonl for full activity log

    HOW IT WORKS:
    1. Creates a SessionLogger on run()
    2. Registers SDK hooks for tool call logging
    3. Overrides message handlers to log before displaying
    4. Closes the logger when done
    """

    log_path: Optional[str] = None
    """Path to JSONL log file. If None, logging is disabled."""

    session_id: Optional[str] = None
    """Session ID for log entries. Auto-generated if None."""

    # Internal logger instance
    _logger: Optional[SessionLogger] = field(default=None, init=False)

    def _build_options(self):
        """Override to inject logging hooks into SDK options."""
        options = super()._build_options()

        # Register pre/post tool use hooks for logging
        if self.log_path:
            hooks = {
                "PreToolUse": [
                    HookMatcher(matcher=None, hooks=[self._log_pre_tool_hook]),
                ],
                "PostToolUse": [
                    HookMatcher(matcher=None, hooks=[self._log_post_tool_hook]),
                ],
            }
            # Merge with any existing hooks
            if hasattr(options, 'hooks') and options.hooks:
                for event, matchers in hooks.items():
                    if event in options.hooks:
                        options.hooks[event].extend(matchers)
                    else:
                        options.hooks[event] = matchers
            else:
                options = type(options)(**{**options.__dict__, "hooks": hooks})

        return options

    async def run(self, prompt: str) -> None:
        """Override to initialize logger and log the prompt."""
        if self.log_path:
            self._logger = SessionLogger(
                log_path=self.log_path,
                session_id=self.session_id,
                agent_name=self.title,
            )
            self._logger.log_user_message(prompt)

        try:
            await super().run(prompt)
        finally:
            if self._logger:
                self._logger.close()
                self._logger = None

    def _handle_result_message(self, msg: ResultMessage, state: StreamState) -> None:
        """Override to log final metrics."""
        super()._handle_result_message(msg, state)

        if self._logger:
            self._logger.log_result(
                cost_usd=msg.total_cost_usd,
                turns=msg.num_turns,
                duration_ms=msg.duration_ms,
            )

    def _handle_system_message(self, msg: SystemMessage) -> None:
        """Override to log tool results."""
        super()._handle_system_message(msg)

        if self._logger and msg.subtype == "tool_result":
            content = msg.data.get("content", "")
            is_error = msg.data.get("is_error", False)
            self._logger.log_tool_result(
                tool_name="unknown",  # Tool name not in SystemMessage
                output=str(content),
                is_error=is_error,
            )

    # ── SDK Hook Callbacks ──
    # These are called by the SDK's hook system before/after tool execution.

    async def _log_pre_tool_hook(
        self, input_data: dict, tool_use_id: str | None, context: dict
    ) -> dict:
        """SDK hook: log before tool execution."""
        if self._logger:
            tool_name = input_data.get("tool_name", "unknown")
            tool_input = input_data.get("tool_input", {})
            self._logger.log_tool_call(tool_name, tool_input)
        return {}  # Empty dict = proceed normally

    async def _log_post_tool_hook(
        self, input_data: dict, tool_use_id: str | None, context: dict
    ) -> dict:
        """SDK hook: log after tool execution."""
        # Post-tool hook fires after tool runs. We could log timing here.
        return {}
