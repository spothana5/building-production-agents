#!/usr/bin/env python3
"""
Tutorial 22 — Prefix Demo

This example demonstrates PrefixedAgent from ../prefix.py.

Read ../prefix.py end-to-end first. It has the design rationale and
extensive teaching comments. Then run this file to see it in action.
"""

import asyncio
import sys
from pathlib import Path

# Import from the project root (siblings of this folder)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from prefix import PrefixedAgent


async def main():
    agent = PrefixedAgent(
        model="sonnet",
        allowed_tools=[],
        system_prompt="Be concise.",
        title="PREFIX",
    )

    await agent.run('Say hello. Be brief.')

    if agent.result_message:
        print(f"\nCost: ${agent.result_message.total_cost_usd:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
