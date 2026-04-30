#!/usr/bin/env python3
"""
Example 03: Planning Agent
===========================
Layer 3: Task decomposition

This agent plans before acting. It breaks a complex task into steps,
then executes each step methodically.

Usage:
    python examples/03_planning_agent.py
"""

import asyncio

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent import PlanningAgent


async def main():
    # "detailed" mode gives engineering-focused planning
    agent = PlanningAgent(
        model="sonnet",
        allowed_tools=["Read", "Glob", "Grep"],
        permission_mode="bypassPermissions",
        planning_mode="detailed",
        task_description="Analyze a Python project structure",
        title="PLANNING AGENT",
    )

    await agent.run(
        "Analyze this project: what modules exist, how are they connected, "
        "and what design patterns are used?"
    )


if __name__ == "__main__":
    asyncio.run(main())
