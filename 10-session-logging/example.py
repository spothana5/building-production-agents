#!/usr/bin/env python3
"""
Example 09: Logged Agent — JSONL Session Logging
==================================================
Layer 9: Logging and debugging

Records all agent activity to a structured JSONL file for debugging,
auditing, and cost tracking.

Usage:
    python examples/09_logged_agent.py
"""

import asyncio
import json

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from logging_ import LoggedAgent, SessionLogger


async def main():
    log_file = "/tmp/agent_session.jsonl"

    # LoggedAgent auto-logs everything to JSONL
    agent = LoggedAgent(
        model="sonnet",
        allowed_tools=["Read", "Glob"],
        permission_mode="bypassPermissions",
        system_prompt="Be concise.",
        title="LOGGED AGENT",
        log_path=log_file,
    )

    await agent.run("How many Python files are in this project?")

    # Read and display the log
    print(f"\n--- Session log ({log_file}) ---")
    with open(log_file) as f:
        for line in f:
            entry = json.loads(line)
            print(f"  [{entry['type']}] {json.dumps(entry, indent=None)[:100]}...")

    # Cleanup
    import os
    os.unlink(log_file)


if __name__ == "__main__":
    asyncio.run(main())
