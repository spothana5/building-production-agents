#!/usr/bin/env python3
"""
Tutorial 18 — Claude Code-Compatible Logger Demo

The ClaudeCodeLogger writes JSONL entries in the format Claude Code uses.
This demo creates a logger and writes a few sample entries to a temp file.
"""

import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cc_logger import ClaudeCodeLogger


def main():
    log_path = Path(tempfile.mkdtemp()) / "session.jsonl"
    logger = ClaudeCodeLogger(log_path=str(log_path), agent_name="DEMO_AGENT")

    logger.log_user_message(content="What is 2+2?", parent_uuid=None, thinking_metadata=None)
    logger.log_assistant_message(
        message_id="msg_demo_1",
        content=[{"type": "text", "text": "4."}],
        model="claude-sonnet-4-6",
        usage={"input_tokens": 5, "output_tokens": 1},
        stop_reason="end_turn",
    )

    print(f"Wrote sample log to: {log_path}")
    print()
    print("Contents:")
    print(log_path.read_text())


if __name__ == "__main__":
    main()
