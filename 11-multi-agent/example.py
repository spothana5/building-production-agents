#!/usr/bin/env python3
"""
Example 10: Multi-Agent Team
==============================
Layer 10: Multi-agent orchestration

Run multiple specialized agents that share context via memory.
Supports both sequential (pipeline) and parallel (scatter-gather) patterns.

Usage:
    python examples/10_multi_agent.py
"""

import asyncio

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent import AgentTeam, MemoryStore
from multi import AgentRole


async def main():
    # ── Sequential pipeline ──
    # Agents run one after another. Each sees what previous agents found.

    print("=" * 60)
    print("  SEQUENTIAL PIPELINE")
    print("=" * 60)

    team = AgentTeam(
        cwd=".",
        memory=MemoryStore(),  # Shared memory between agents
    )

    # Agent 1: Research
    team.add_role(AgentRole(
        name="researcher",
        model="sonnet",
        tools=["Read", "Glob", "Grep"],
        permission_mode="bypassPermissions",
        system_prompt="You are a code researcher. Be thorough and precise.",
        prompt="List all Python modules in this project and describe what each one does",
    ))

    # Agent 2: Summarize (sees researcher's findings in memory)
    team.add_role(AgentRole(
        name="summarizer",
        model="haiku",  # Cheaper model for summarization
        tools=[],        # No tools needed — just summarize
        permission_mode="bypassPermissions",
        system_prompt="You write clear, concise technical summaries.",
        prompt="Based on the research findings, write a 3-sentence project summary",
    ))

    results = await team.run_sequential()
    print(f"\nPipeline success: {team.all_completed}")
    print(f"Total cost: ${team.total_cost:.4f}")


if __name__ == "__main__":
    asyncio.run(main())
