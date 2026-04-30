#!/usr/bin/env python3
"""
Tutorial 15 — Prompt Control Demo

This example demonstrates AdvancedPromptAgent from ../prompts.py.

Read ../prompts.py end-to-end first. It has the design rationale and
extensive teaching comments. Then run this file to see it in action.
"""

import asyncio
import sys
from pathlib import Path

# Import from the project root (siblings of this folder)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from prompts import AdvancedPromptAgent


async def main():
    agent = AdvancedPromptAgent(
        model="sonnet",
        allowed_tools=[],
        system_prompt="Be concise.",
        title="PROMPT CONTROL",
    )

    await agent.run('Hello. Who are you and what is your purpose?')

    if agent.result_message:
        print(f"\nCost: ${agent.result_message.total_cost_usd:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
