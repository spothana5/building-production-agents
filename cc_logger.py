"""
Claude Code-Compatible JSONL Logger — Threaded Session Logs
=============================================================

WHAT THIS DOES:
  Records agent activity in the EXACT format that Claude Code uses
  for its session logs. This means logs are readable by Claude Code's
  built-in log viewer and analysis tools.

FORMAT SPECIFICATION:
  Each line is a JSON object. Every entry has these common fields:

  ┌─────────────────┬──────────────────────────────────────────────────┐
  │ Field           │ What it means                                    │
  ├─────────────────┼──────────────────────────────────────────────────┤
  │ parentUuid      │ UUID of the previous message (creates a chain)   │
  │ isSidechain     │ Whether this is a branched conversation          │
  │ userType        │ "external" for user messages                     │
  │ cwd             │ Working directory of the agent                   │
  │ sessionId       │ Unique ID for this entire session                │
  │ version         │ Protocol version (e.g. "2.0.33")                 │
  │ type            │ "user" | "assistant" | "summary"                 │
  │ uuid            │ Unique ID for THIS specific message              │
  │ timestamp       │ ISO 8601 timestamp (UTC)                         │
  └─────────────────┴──────────────────────────────────────────────────┘

  Plus optional fields: gitBranch, agentName, isSubagent, parentAgentSessionId

HOW THREADING WORKS (parentUuid chains):
  Each message points to the PREVIOUS message via parentUuid:

    msg1 (user prompt)      ← parentUuid: None (first message)
      │
    msg2 (assistant reply)  ← parentUuid: msg1.uuid
      │
    msg3 (tool result)      ← parentUuid: msg2.uuid
      │
    msg4 (assistant reply)  ← parentUuid: msg3.uuid

  This chain lets log viewers reconstruct the conversation flow.
  The _last_uuid field tracks the current chain position.

DIFFERENCE FROM logging_.py (Layer 9):
  logging_.py writes simple independent events — each line stands alone.
  THIS module writes THREADED logs where every message points to its
  parent via parentUuid. It also:
  - Uses Claude Code's exact field names (parentUuid, not parent_uuid)
  - Auto-detects git branch via subprocess
  - Tracks message IDs with _uuid_map for cross-referencing
  - Supports sub-agent metadata (isSubagent, parentAgentSessionId)

DESIGN DECISION — Why Claude Code format:
  Claude Code already has tools for viewing and analyzing JSONL session
  logs. By using the same format, our logs are immediately compatible
  with those tools. No custom viewer needed.
"""

import json
import subprocess
import uuid as uuid_mod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


# ─── ClaudeCodeLogger: the main class ───

@dataclass
class ClaudeCodeLogger:
    """
    JSONL logger compatible with Claude Code's session log format.

    Creates threaded logs with UUID parent chains, git branch detection,
    and tool metadata tracking.

    Example — Full lifecycle:
        logger = ClaudeCodeLogger(
            log_path="/tmp/session.jsonl",
            cwd="/path/to/project",
            agent_name="CODE REVIEWER",
        )

        # Log the user's prompt
        logger.log_user_message("Review this code")

        # Log Claude's response
        logger.log_assistant_message(
            message_id="msg_123",
            content=[{"type": "text", "text": "I'll review the code."}],
            model="claude-sonnet-4-6",
        )

        # Log a tool result
        logger.log_tool_result(
            tool_use_id="tool_456",
            content="File contents here...",
            tool_metadata={"execution_time_seconds": 0.5},
        )

        # Log final summary and close
        logger.log_summary("Completed: 5 turns, $0.02")
        logger.close()

    FILE OUTPUT (one JSON object per line):
        {"parentUuid":null,"type":"user","uuid":"abc-123","message":{...},...}
        {"parentUuid":"abc-123","type":"assistant","uuid":"def-456","message":{...},...}
    """

    # ─── Configuration ───

    log_path: str
    """Path to the JSONL log file. Created if it doesn't exist.
    Parent directories are created automatically."""

    session_id: Optional[str] = None
    """Unique session identifier. Auto-generated UUID if None.
    Use the same session_id across multiple logger instances
    to group logs from the same conversation."""

    cwd: Optional[str] = None
    """Working directory. Included in every log entry for context."""

    version: str = "2.0.33"
    """Protocol version string. Matches Claude Code's format version."""

    agent_name: Optional[str] = None
    """Name of the agent. Added to entries as "agentName" field.
    Useful for filtering logs in multi-agent systems."""

    is_subagent: bool = False
    """Whether this logger is for a sub-agent. Sets "isSubagent" field."""

    parent_agent_session_id: Optional[str] = None
    """Session ID of the parent agent. For multi-agent log correlation."""

    git_branch: Optional[str] = None
    """Git branch name. Auto-detected from cwd if None."""

    # ─── Internal state ───
    # These track the threading chain and message ID mapping.

    _uuid_map: dict[str, str] = field(default_factory=dict, init=False)
    """Maps SDK message_id → our UUID. Used to cross-reference messages.
    When the SDK says "this is response to msg_123", we can find our
    UUID for that message."""

    _last_uuid: Optional[str] = field(default=None, init=False)
    """UUID of the most recent log entry. Becomes the parentUuid of
    the NEXT entry, creating the threading chain."""

    _file: Any = field(default=None, init=False)
    """File handle for the JSONL log file."""

    # ─────────────────────────────────────────────
    # INITIALIZATION
    # ─────────────────────────────────────────────

    def __post_init__(self):
        """
        Initialize the logger: generate session ID, detect git branch,
        open log file for appending.
        """
        # Auto-generate session ID if not provided
        if self.session_id is None:
            self.session_id = str(uuid_mod.uuid4())

        # Auto-detect git branch if not provided
        if self.git_branch is None:
            self.git_branch = self._detect_git_branch()

        # Ensure log directory exists and open file
        path = Path(self.log_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self._file = open(path, "a", encoding="utf-8")  # ← Append mode (don't overwrite)

    # ─────────────────────────────────────────────
    # HELPERS
    # ─────────────────────────────────────────────

    def _detect_git_branch(self) -> Optional[str]:
        """
        Auto-detect the current git branch from cwd.

        Runs `git branch --show-current` as a subprocess.
        Returns None if not in a git repo or git is not installed.
        Times out after 5 seconds (subprocess.run timeout).
        """
        try:
            result = subprocess.run(
                ["git", "branch", "--show-current"],
                capture_output=True, text=True,
                cwd=self.cwd or ".",
                timeout=5,                    # ← Don't hang if git is slow
            )
            branch = result.stdout.strip()
            return branch if branch and result.returncode == 0 else None
        except Exception:
            return None                        # ← Not in a git repo or git not installed

    def _make_uuid(self) -> str:
        """Generate a new UUID v4 string."""
        return str(uuid_mod.uuid4())

    def _timestamp(self) -> str:
        """Get current timestamp in ISO 8601 format (UTC)."""
        return datetime.now(timezone.utc).isoformat()

    # ─────────────────────────────────────────────
    # BASE ENTRY BUILDER
    # ─────────────────────────────────────────────
    # Every log entry shares these common fields. This method
    # builds the template that specific log methods fill in.

    def _base_entry(self, entry_type: str, msg_uuid: Optional[str] = None) -> dict:
        """
        Create a base log entry with Claude Code's standard fields.

        Args:
            entry_type: "user", "assistant", or "summary"
            msg_uuid: UUID for this entry. Auto-generated if None.

        Returns:
            Dict with all common fields populated. Caller adds
            type-specific fields (message, summary, etc.)
        """
        if msg_uuid is None:
            msg_uuid = self._make_uuid()

        entry: dict[str, Any] = {
            "parentUuid": self._last_uuid,     # ← Points to previous entry (threading)
            "isSidechain": False,               # ← Not a branched conversation
            "userType": "external",             # ← User-initiated
            "cwd": self.cwd,                    # ← Working directory context
            "sessionId": self.session_id,       # ← Groups entries into a session
            "version": self.version,            # ← Protocol version
            "type": entry_type,                 # ← "user", "assistant", or "summary"
            "uuid": msg_uuid,                   # ← Unique ID for THIS entry
            "timestamp": self._timestamp(),     # ← When this entry was created
        }

        # ── Optional metadata fields ──
        if self.git_branch:
            entry["gitBranch"] = self.git_branch              # ← Audit context
        if self.agent_name:
            entry["agentName"] = self.agent_name              # ← Multi-agent filtering
        if self.is_subagent:
            entry["isSubagent"] = True                        # ← Sub-agent marker
        if self.parent_agent_session_id:
            entry["parentAgentSessionId"] = self.parent_agent_session_id  # ← Parent link

        return entry

    def _write(self, entry: dict) -> None:
        """Write a single entry as one JSON line. Flush immediately."""
        self._file.write(json.dumps(entry, ensure_ascii=False) + "\n")
        self._file.flush()  # ← Flush after every entry (crash-safe)

    # ─────────────────────────────────────────────
    # LOG METHODS
    # ─────────────────────────────────────────────
    # Each method logs a specific message type and updates the
    # threading chain (_last_uuid).

    def log_user_message(self, content: str, parent_uuid: Optional[str] = None) -> str:
        """
        Log a user message (initial prompt or follow-up).

        Args:
            content: The user's text
            parent_uuid: Override parent (for branching). Usually None.

        Returns:
            UUID of the logged message (for chaining).
        """
        msg_uuid = self._make_uuid()
        if parent_uuid:
            self._last_uuid = parent_uuid      # ← Override chain position

        entry = self._base_entry("user", msg_uuid)
        entry["message"] = {"role": "user", "content": content}

        self._write(entry)
        self._last_uuid = msg_uuid             # ← Advance the chain
        return msg_uuid

    def log_assistant_message(
        self,
        message_id: str,
        content: list[dict[str, Any]],
        model: Optional[str] = None,
        usage: Optional[dict] = None,
        stop_reason: Optional[str] = None,
    ) -> str:
        """
        Log an assistant message (Claude's response).

        Args:
            message_id: SDK's message ID (e.g. "msg_abc123")
            content: List of content blocks:
                [{"type": "text", "text": "..."}, {"type": "tool_use", ...}]
            model: Model ID that generated this response
            usage: Token usage stats {"input_tokens": N, "output_tokens": N}
            stop_reason: Why the model stopped ("end_turn", "tool_use", etc.)

        Returns:
            UUID of the logged message.
        """
        msg_uuid = self._make_uuid()
        self._uuid_map[message_id] = msg_uuid  # ← Map SDK ID → our UUID

        entry = self._base_entry("assistant", msg_uuid)

        # Build the message data dict
        msg_data: dict[str, Any] = {"role": "assistant", "content": content}
        if model:
            msg_data["model"] = model
            msg_data["id"] = message_id         # ← SDK's message ID
            msg_data["type"] = "message"        # ← Claude Code expects this
        if usage:
            msg_data["usage"] = usage           # ← Token counts
        if stop_reason is not None:
            msg_data["stop_reason"] = stop_reason
            msg_data["stop_sequence"] = None    # ← Claude Code expects this field

        entry["message"] = msg_data

        self._write(entry)
        self._last_uuid = msg_uuid              # ← Advance the chain
        return msg_uuid

    def log_tool_result(
        self,
        tool_use_id: str,
        content: Any,
        is_error: bool = False,
        tool_metadata: Optional[dict] = None,
    ) -> str:
        """
        Log a tool execution result.

        This is logged as a "user" type (because the tool result is sent
        back to Claude as if the user provided it — that's how the API works).

        Args:
            tool_use_id: ID of the tool_use block this is a result for
            content: The tool's output (string or structured data)
            is_error: Whether the tool failed
            tool_metadata: Extra metadata (execution_time_seconds, is_mcp, etc.)

        Returns:
            UUID of the logged message.
        """
        msg_uuid = self._make_uuid()

        entry = self._base_entry("user", msg_uuid)
        entry["message"] = {
            "role": "user",
            "content": [{
                "tool_use_id": tool_use_id,     # ← Links to the tool_use block
                "type": "tool_result",
                "content": content,
                "is_error": is_error,
            }],
        }

        # ── Tool metadata (execution time, MCP info, etc.) ──
        if tool_metadata:
            entry["toolUseResult"] = tool_metadata  # ← Claude Code uses this field name

        self._write(entry)
        self._last_uuid = msg_uuid
        return msg_uuid

    def log_summary(self, summary: str) -> str:
        """
        Log a session summary (usually at the end).

        The summary is a human-readable string like:
        "Completed: 5 turns, $0.02 cost, 12 tool calls"

        leafUuid points to the last message in the session —
        tools can use it to find the end of the conversation.
        """
        msg_uuid = self._make_uuid()
        entry = self._base_entry("summary", msg_uuid)
        entry["summary"] = summary
        if self._last_uuid:
            entry["leafUuid"] = self._last_uuid  # ← Points to the final message
        self._write(entry)
        return msg_uuid

    def log_event(self, event_type: str, data: dict) -> str:
        """
        Log a generic event (sub-agent lifecycle, custom events, etc.).

        Used for events that don't fit the user/assistant/summary pattern.
        The event_type becomes the "type" field, and data goes into "data".
        """
        msg_uuid = self._make_uuid()
        entry = self._base_entry(event_type, msg_uuid)
        entry["data"] = data
        self._write(entry)
        return msg_uuid

    # ─────────────────────────────────────────────
    # CLEANUP
    # ─────────────────────────────────────────────

    def close(self) -> None:
        """Flush any buffered data and close the log file."""
        if self._file and not self._file.closed:
            self._file.flush()  # ← Ensure all data is written
            self._file.close()

    @property
    def last_uuid(self) -> Optional[str]:
        """UUID of the most recent log entry."""
        return self._last_uuid
