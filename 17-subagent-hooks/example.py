#!/usr/bin/env python3
"""
Tutorial 17 — Subagent Hooks Demo

This example demonstrates SubagentTrackingAgent from ../subagent_hooks.py.

Read ../subagent_hooks.py end-to-end first. It has the design rationale and
extensive teaching comments. Then run this file to see it in action.
"""

import asyncio
import sys
from pathlib import Path

# Import from the project root (siblings of this folder)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from subagent_hooks import SubagentTrackingAgent


async def main():
    agent = SubagentTrackingAgent(
        model="sonnet",
        allowed_tools=[],
        system_prompt="Be concise.",
        title="SUBAGENT HOOKS",
    )

    await agent.run('Run a single tool call. Be brief.')

    if agent.result_message:
        print(f"\nCost: ${agent.result_message.total_cost_usd:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
