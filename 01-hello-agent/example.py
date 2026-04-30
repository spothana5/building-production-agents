#!/usr/bin/env python3
"""
Tutorial 01 — Hello Agent
==========================

The simplest possible working agent. ~30 lines.

Imports `Agent` from agent.py at the project root (one level up).
That's the same agent.py used by every tutorial in the series.

Usage:
    python example.py
    python example.py "Your custom prompt"
"""

import asyncio
import sys
from pathlib import Path

# Add project root to sys.path so `from agent import Agent` finds ../agent.py
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import Agent


async def main():
    prompt = sys.argv[1] if len(sys.argv) > 1 else "What is 2 + 2? Explain briefly."

    agent = Agent(
        model="sonnet",                # Friendly alias → resolved by models.py
        allowed_tools=[],              # No tools = chat-only mode
        system_prompt="Be concise.",
        title="HELLO AGENT",
    )

    await agent.run(prompt)

    if agent.result_message:
        print(f"\nCost: ${agent.result_message.total_cost_usd:.4f}")
        print(f"Turns: {agent.result_message.num_turns}")


if __name__ == "__main__":
    asyncio.run(main())
