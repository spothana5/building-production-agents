#!/usr/bin/env python3
"""
Tutorial 13 — Output Modes Demo

This example demonstrates DualModeAgent from ../output_modes.py.

Read ../output_modes.py end-to-end first. It has the design rationale and
extensive teaching comments. Then run this file to see it in action.
"""

import asyncio
import sys
from pathlib import Path

# Import from the project root (siblings of this folder)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from output_modes import DualModeAgent


async def main():
    agent = DualModeAgent(
        model="sonnet",
        allowed_tools=[],
        system_prompt="Be concise.",
        title="OUTPUT MODES",
    )

    await agent.run('Tell me an interesting fact. Be brief.')

    if agent.result_message:
        print(f"\nCost: ${agent.result_message.total_cost_usd:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
