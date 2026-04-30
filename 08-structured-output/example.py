#!/usr/bin/env python3
"""
Example 07: Structured Output — JSON Schema
=============================================
Layer 7: Structured outputs

Forces Claude to return data matching a specific JSON schema.
The result is a parseable Python dict, not free-form text.

Usage:
    python examples/07_structured_output.py
"""

import asyncio

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent import StructuredAgent


async def main():
    # ── Custom schema ──
    agent = StructuredAgent(
        model="sonnet",
        allowed_tools=["Read", "Glob"],
        permission_mode="bypassPermissions",
        schema_name="project_info",
        schema={
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Project name"},
                "language": {"type": "string", "description": "Primary language"},
                "file_count": {"type": "integer", "description": "Number of source files"},
                "modules": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "List of module names",
                },
                "summary": {"type": "string", "description": "One-sentence summary"},
            },
            "required": ["name", "language", "file_count", "modules", "summary"],
        },
        title="STRUCTURED AGENT",
    )

    await agent.run("Analyze this project and return structured info about it")

    # Access the parsed result
    if agent.parsed_result:
        data = agent.parsed_result
        print(f"\nParsed result:")
        print(f"  Name: {data.get('name')}")
        print(f"  Language: {data.get('language')}")
        print(f"  Files: {data.get('file_count')}")
        print(f"  Modules: {data.get('modules')}")
        print(f"  Summary: {data.get('summary')}")

    # ── Using convenience builders ──
    # StructuredAgent.for_analysis() and .for_checklist() create
    # agents with pre-built schemas for common patterns.
    print("\n--- Analysis schema agent ---")
    analyzer = StructuredAgent.for_analysis(
        model="haiku",
        allowed_tools=["Read"],
        permission_mode="bypassPermissions",
        title="ANALYZER",
    )
    # analyzer.schema is pre-configured with findings, recommendations, etc.
    print(f"Schema: {analyzer.schema_name}")


if __name__ == "__main__":
    asyncio.run(main())
