#!/usr/bin/env python3
"""
Tutorial 03 — Streaming Loop Demo

Same agent as Tutorial 01, but this README walks through what's *inside*
the Agent class: streaming events, message types, lifecycle.

Imports `Agent` from ../agent.py (the project-root source we're studying).
"""

import asyncio
import sys
from pathlib import Path

# Project root holds the shared agent.py and models.py.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import Agent


async def main():
    prompt = sys.argv[1] if len(sys.argv) > 1 else (
        "List 3 interesting facts about the Pacific Ocean. Be brief."
    )

    agent = Agent(
        model="sonnet",
        allowed_tools=[],
        system_prompt="Be concise.",
        title="STREAMING DEMO",
    )

    # `agent.run(prompt)` internally:
    #   1. Builds ClaudeAgentOptions from the dataclass fields
    #   2. Creates a ClaudeSDKClient
    #   3. Calls await client.connect()
    #   4. Calls await client.query(prompt)
    #   5. Iterates the message stream:
    #        StreamEvent      → text/tool input chunks (live)
    #        AssistantMessage → complete turn
    #        SystemMessage    → tool results
    #        ResultMessage    → final metrics
    #   6. Calls await client.disconnect() in cleanup
    #
    # The streaming output you see in your terminal IS the agent loop
    # working in real time.
    await agent.run(prompt)

    if agent.result_message:
        print(f"\n──── METRICS ────")
        print(f"  Cost:   ${agent.result_message.total_cost_usd:.6f}")
        print(f"  Turns:  {agent.result_message.num_turns}")


if __name__ == "__main__":
    asyncio.run(main())
