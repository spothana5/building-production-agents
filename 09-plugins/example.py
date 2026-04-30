#!/usr/bin/env python3
"""
Example 08: Plugin System — Load Agent from File
==================================================
Layer 8: Extensibility

Load agent configurations from YAML+Markdown files. This makes agents
portable and configurable without code changes.

Usage:
    python examples/08_plugin_agent.py
"""

import asyncio
from pathlib import Path

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent import PluginLoader


# First, create a sample plugin file
SAMPLE_PLUGIN = """---
name: code-reviewer
description: Reviews Python code for quality issues
model: sonnet
tools: Read, Glob, Grep
effort: high
permission_mode: bypassPermissions
---

You are a senior code reviewer. When analyzing code:

1. Check for security vulnerabilities (injection, auth issues)
2. Check for performance problems (N+1 queries, memory leaks)
3. Check for code clarity (naming, documentation, structure)
4. Suggest specific improvements with code examples

Be thorough but concise. Focus on actionable feedback.
"""


async def main():
    # Create the plugin file
    plugin_dir = Path("/tmp/agent_plugins")
    plugin_dir.mkdir(exist_ok=True)
    plugin_file = plugin_dir / "reviewer.md"
    plugin_file.write_text(SAMPLE_PLUGIN)

    print("--- Loading single plugin ---")

    # Load an agent from the plugin file
    agent = PluginLoader.load_agent(plugin_file)
    print(f"Loaded: {agent.title}")
    print(f"Model: {agent.model}")
    print(f"Tools: {agent.allowed_tools}")

    # Load with overrides (file says sonnet, we override to haiku)
    agent_fast = PluginLoader.load_agent(plugin_file, model="haiku")
    print(f"\nWith override: model={agent_fast.model}")

    # Load all plugins from a directory
    print("\n--- Loading directory ---")
    agents = PluginLoader.load_directory(plugin_dir)
    for name, a in agents.items():
        print(f"  {name}: model={a.model}, tools={a.allowed_tools}")

    # Run the loaded agent
    print("\n--- Running loaded agent ---")
    await agent.run("Review the agent.py file in this project for quality issues")

    # Cleanup
    plugin_file.unlink()
    plugin_dir.rmdir()


if __name__ == "__main__":
    asyncio.run(main())
