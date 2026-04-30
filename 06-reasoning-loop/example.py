#!/usr/bin/env python3
"""
Example 06: Reasoning Loop — Multi-Step Agent
===============================================
Layer 6: Iteration loop

Runs a sequence of prompts, carrying context between steps via memory.
Each step builds on the results of previous steps.

Usage:
    python examples/06_reasoning_loop.py
"""

import asyncio

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent import ReasoningAgent, MemoryStore


async def main():
    # Optional: use persistent memory across sessions
    memory = MemoryStore()  # In-memory only for this demo

    agent = ReasoningAgent(
        model="sonnet",
        allowed_tools=["Read", "Glob", "Grep"],
        permission_mode="bypassPermissions",
        system_prompt="You are analyzing a Python project. Be concise.",
        title="REASONING",
        memory=memory,
        max_retries=1,
    )

    # Define a multi-step analysis
    results = await agent.run_steps([
        "List all Python source files in this project (src/ directory)",
        "Based on the files found, identify the main modules and their purpose",
        "Summarize the project architecture in 3-5 bullet points",
    ])

    # Check results
    print(f"\nAll completed: {agent.all_completed}")
    print(f"Total cost: ${agent.total_cost:.4f}")

    for r in results:
        status = "OK" if r.completed else f"FAILED: {r.error}"
        print(f"  Step {r.step_index + 1}: {status} ({r.turns} turns, ${r.cost_usd:.4f})")


if __name__ == "__main__":
    asyncio.run(main())
