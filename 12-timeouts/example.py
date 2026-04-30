#!/usr/bin/env python3
"""
Tutorial 12 — Timeouts Demo

This example demonstrates TimeoutAgent from ../timeout.py.

Read ../timeout.py end-to-end first. It has the design rationale and
extensive teaching comments. Then run this file to see it in action.
"""

import asyncio
import sys
from pathlib import Path

# Import from the project root (siblings of this folder)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from timeout import TimeoutAgent


async def main():
    agent = TimeoutAgent(
        model="sonnet",
        allowed_tools=[],
        system_prompt="Be concise.",
        title="TIMEOUTS",
    )

    await agent.run('What time is it in three time zones? Be brief.')

    if agent.result_message:
        print(f"\nCost: ${agent.result_message.total_cost_usd:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
