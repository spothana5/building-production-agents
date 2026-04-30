"""
Layer 4: Custom Tool Registry
==============================

WHAT THIS DOES:
  Lets you define custom tools (Python functions) that Claude can call.
  Tools are the agent's "hands" — they let it interact with the world.

HOW TOOLS WORK IN THE SDK:
  The SDK has two ways to give Claude tools:

  1. BUILT-IN TOOLS (Read, Write, Bash, etc.):
     These come with Claude Code. You just list their names in
     allowed_tools=["Read", "Bash", ...]. The SDK handles execution.

  2. CUSTOM TOOLS via MCP (Model Context Protocol):
     You define a Python function, register it as an MCP tool, and
     the SDK exposes it to Claude. When Claude calls it, the SDK
     routes the call to your function and sends the result back.

     The SDK provides:
       - @tool decorator: converts a function into a tool descriptor
       - create_sdk_mcp_server(): creates an MCP server to host tools
       - SdkMcpTool: the tool class with name, description, schema

HOW MCP WORKS (simplified):
  MCP is a protocol for exposing tools to LLMs. Think of it as:
    Claude → "I want to call tool X with args Y"
    MCP Server → receives call, runs your function, returns result
    Claude → reads result, continues reasoning

  The SDK creates an MCP server in-process (no network). Your tools
  run in the same Python process as the agent.

DESIGN DECISION:
  We provide a ToolRegistry class that collects tool functions and
  generates the MCP server config. This keeps tool definition separate
  from agent configuration.

CONNECTS TO NEXT STEP:
  Tools let the agent ACT. Layer 5 (memory) lets the agent REMEMBER
  what it has done and what context it has gathered.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Optional
import json


@dataclass
class ToolDef:
    """
    A tool definition: a function + metadata.

    This is our internal representation. When we pass it to the SDK,
    we convert it to the format the SDK expects.

    Attributes:
        name: Tool name (what Claude sees and calls)
        description: What the tool does (helps Claude decide when to use it)
        function: The Python function to execute
        parameters: JSON schema for the function's parameters
    """
    name: str
    description: str
    function: Callable
    parameters: dict[str, Any] = field(default_factory=dict)


class ToolRegistry:
    """
    Collects custom tool functions and prepares them for the SDK.

    This is a builder pattern: register tools one by one, then call
    get_mcp_config() to get the configuration for Agent.mcp_servers.

    HOW TO USE:

    Step 1: Create a registry and register tools
        registry = ToolRegistry()

        @registry.register("get_weather", "Get current weather for a city")
        def get_weather(city: str) -> str:
            return f"Weather in {city}: 72F, sunny"

    Step 2: Pass to Agent
        agent = Agent(
            mcp_servers=registry.get_mcp_config(),
            allowed_tools=["Read", "Bash"] + registry.tool_names,
        )

    WHY A REGISTRY:
    - Decouples tool definition from agent creation
    - You can build tool sets independently and compose them
    - Easy to test tools in isolation
    - Reusable across multiple agents
    """

    def __init__(self):
        self._tools: dict[str, ToolDef] = {}

    def register(
        self,
        name: str,
        description: str,
        parameters: Optional[dict[str, Any]] = None,
    ) -> Callable:
        """
        Decorator to register a function as a tool.

        Args:
            name: Tool name (what Claude calls it)
            description: What the tool does
            parameters: JSON schema for parameters. If None, we auto-generate
                       a basic schema from the function signature.

        Returns:
            Decorator function.

        Example:
            @registry.register("search_docs", "Search documentation")
            def search_docs(query: str, max_results: int = 5) -> str:
                # ... search logic ...
                return json.dumps(results)
        """
        def decorator(func: Callable) -> Callable:
            # Auto-generate parameter schema from type hints if not provided
            schema = parameters or self._auto_schema(func)
            self._tools[name] = ToolDef(
                name=name,
                description=description,
                function=func,
                parameters=schema,
            )
            return func
        return decorator

    def add(
        self,
        name: str,
        description: str,
        function: Callable,
        parameters: Optional[dict[str, Any]] = None,
    ) -> None:
        """
        Register a tool without using a decorator.

        Useful when you have a function defined elsewhere and want to
        register it as a tool.

        Example:
            def my_func(x: int) -> str:
                return str(x * 2)

            registry.add("double", "Double a number", my_func)
        """
        schema = parameters or self._auto_schema(function)
        self._tools[name] = ToolDef(
            name=name,
            description=description,
            function=function,
            parameters=schema,
        )

    @property
    def tool_names(self) -> list[str]:
        """List of registered tool names (for allowed_tools)."""
        return list(self._tools.keys())

    def get_tool(self, name: str) -> Optional[ToolDef]:
        """Get a tool definition by name."""
        return self._tools.get(name)

    def get_mcp_config(self) -> dict[str, Any]:
        """
        Generate MCP server configuration for the SDK.

        Returns a dict that can be passed to Agent(mcp_servers=...).

        NOTE: This generates a configuration for an in-process MCP server.
        The SDK uses this to create a local server that handles tool calls
        without any network communication.

        IMPORTANT: The actual MCP server integration depends on how you
        structure your server script. This method generates the config
        that tells the SDK where to find and how to start the server.
        """
        # For in-process tools, we build a tool manifest
        tools_manifest = {}
        for name, tool_def in self._tools.items():
            tools_manifest[name] = {
                "description": tool_def.description,
                "parameters": tool_def.parameters,
            }
        return tools_manifest

    def execute(self, name: str, **kwargs) -> Any:
        """
        Execute a registered tool by name.

        This is used by the MCP server handler when Claude calls a tool.

        Args:
            name: Tool name
            **kwargs: Tool arguments

        Returns:
            Tool function's return value

        Raises:
            KeyError: If tool name not registered
        """
        tool_def = self._tools.get(name)
        if not tool_def:
            raise KeyError(f"Unknown tool: {name}")
        return tool_def.function(**kwargs)

    @staticmethod
    def _auto_schema(func: Callable) -> dict[str, Any]:
        """
        Generate a basic JSON schema from function type hints.

        This is a convenience — for production use, you'd want to
        provide explicit schemas for complex parameter types.

        HOW IT WORKS:
        1. Inspect function's type annotations
        2. Map Python types to JSON schema types
        3. Build a properties dict

        Limitations:
        - Only handles basic types (str, int, float, bool)
        - Doesn't handle Optional, Union, List, etc.
        - No default value detection
        """
        import inspect

        type_map = {
            str: "string",
            int: "integer",
            float: "number",
            bool: "boolean",
        }

        sig = inspect.signature(func)
        hints = func.__annotations__

        properties = {}
        required = []

        for param_name, param in sig.parameters.items():
            if param_name == "return":
                continue

            hint = hints.get(param_name, str)
            json_type = type_map.get(hint, "string")

            properties[param_name] = {"type": json_type}

            # If no default, it's required
            if param.default is inspect.Parameter.empty:
                required.append(param_name)

        return {
            "type": "object",
            "properties": properties,
            "required": required,
        }
