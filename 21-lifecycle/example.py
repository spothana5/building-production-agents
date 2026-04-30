#!/usr/bin/env python3
"""
Tutorial 21 — Lifecycle Demo

This example demonstrates RobustAgent from ../lifecycle.py.

Read ../lifecycle.py end-to-end first. It has the design rationale and
extensive teaching comments. Then run this file to see it in action.
"""

import asyncio
import sys
from pathlib import Path

# Import from the project root (siblings of this folder)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lifecycle import RobustAgent


async def main():
    agent = RobustAgent(
        model="sonnet",
        allowed_tools=[],
        system_prompt="Be concise.",
        title="LIFECYCLE",
    )

    await agent.run('Hello. Be brief.')

    if agent.result_message:
        print(f"\nCost: ${agent.result_message.total_cost_usd:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
