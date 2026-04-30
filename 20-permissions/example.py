#!/usr/bin/env python3
"""
Tutorial 20 — Permissions Demo

This example demonstrates PermissionAgent from ../permissions.py.

Read ../permissions.py end-to-end first. It has the design rationale and
extensive teaching comments. Then run this file to see it in action.
"""

import asyncio
import sys
from pathlib import Path

# Import from the project root (siblings of this folder)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from permissions import PermissionAgent


async def main():
    agent = PermissionAgent(
        model="sonnet",
        allowed_tools=[],
        system_prompt="Be concise.",
        title="PERMISSIONS",
    )

    await agent.run('List files in /tmp.')

    if agent.result_message:
        print(f"\nCost: ${agent.result_message.total_cost_usd:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
