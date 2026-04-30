#!/usr/bin/env python3
"""
Example 04: Custom Tool Registry
==================================
Layer 4: Custom tools

Demonstrates defining custom tools that Claude can call.
The ToolRegistry collects tools and generates schemas.

NOTE: Full MCP integration requires running the tools via an MCP server.
This example shows the registry pattern and standalone tool execution.

Usage:
    python examples/04_custom_tools.py
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent import ToolRegistry


def main():
    # Create a registry
    registry = ToolRegistry()

    # Register tools using the decorator pattern
    @registry.register("get_weather", "Get current weather for a city")
    def get_weather(city: str) -> str:
        """Simulated weather lookup."""
        weather_data = {
            "New York": "72F, partly cloudy",
            "London": "59F, rainy",
            "Tokyo": "68F, sunny",
        }
        return weather_data.get(city, f"Weather data not available for {city}")

    @registry.register("calculate", "Perform a math calculation")
    def calculate(expression: str) -> str:
        """Evaluate a math expression safely."""
        try:
            # Only allow safe math operations
            allowed = set("0123456789+-*/.() ")
            if all(c in allowed for c in expression):
                return str(eval(expression))
            return "Error: Invalid expression"
        except Exception as e:
            return f"Error: {e}"

    # Register without decorator
    def greet(name: str, language: str = "en") -> str:
        greetings = {"en": "Hello", "es": "Hola", "ja": "Konnichiwa"}
        return f"{greetings.get(language, 'Hello')}, {name}!"

    registry.add("greet", "Greet someone in their language", greet)

    # Inspect what we have
    print("Registered tools:")
    for name in registry.tool_names:
        tool = registry.get_tool(name)
        print(f"  - {name}: {tool.description}")
        print(f"    Schema: {tool.parameters}")

    # Execute tools directly
    print("\nDirect execution:")
    print(f"  Weather: {registry.execute('get_weather', city='Tokyo')}")
    print(f"  Calc:    {registry.execute('calculate', expression='2 + 3 * 4')}")
    print(f"  Greet:   {registry.execute('greet', name='World', language='es')}")

    # Show MCP config (would be passed to Agent(mcp_servers=...))
    print(f"\nMCP config: {registry.get_mcp_config()}")


if __name__ == "__main__":
    main()
