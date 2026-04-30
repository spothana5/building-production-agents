#!/usr/bin/env python3
"""
Tutorial 14 — Context Files Demo

This example demonstrates ContextAgent from ../context.py.

Read ../context.py end-to-end first. It has the design rationale and
extensive teaching comments. Then run this file to see it in action.
"""

import asyncio
import sys
from pathlib import Path

# Import from the project root (siblings of this folder)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from context import ContextAgent


async def main():
    agent = ContextAgent(
        model="sonnet",
        allowed_tools=[],
        system_prompt="Be concise.",
        title="CONTEXT FILES",
    )

    await agent.run('Summarize the project context above in one paragraph.')

    if agent.result_message:
        print(f"\nCost: ${agent.result_message.total_cost_usd:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
