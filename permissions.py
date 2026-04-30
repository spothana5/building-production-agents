"""
Permission Callbacks — Programmatic Tool Gating
=================================================

WHAT THIS DOES:
  Adds two mechanisms for controlling which tools Claude can use:

  ┌───────────────────┬──────────────────────────────────────────────┐
  │ Mechanism         │ How it works                                 │
  ├───────────────────┼──────────────────────────────────────────────┤
  │ can_use_tool      │ Async callback function called BEFORE every  │
  │ (callback)        │ tool use. Return allow or deny with reason.  │
  │                   │ Most flexible — you can inspect the input.   │
  ├───────────────────┼──────────────────────────────────────────────┤
  │ disallowed_tools  │ Simple list of tool names to block.          │
  │ (blacklist)       │ Always denied. No callback needed.           │
  └───────────────────┴──────────────────────────────────────────────┘

HOW THE SDK HANDLES THE CALLBACK:
  The SDK calls your can_use_tool function before EVERY tool execution:

    your_callback(tool_name: str, tool_input: dict) → dict

  You must return one of:
    {"result": "allow"}                        ← Tool executes normally
    {"result": "deny", "message": "reason"}    ← Tool blocked, Claude sees message

  Claude sees the denial message and adjusts its approach. For example,
  if you deny "rm -rf /", Claude might say "I can't delete files."

USE CASES:
  ┌─────────────────┬────────────────────────────────────────────────┐
  │ Use case        │ How to implement                               │
  ├─────────────────┼────────────────────────────────────────────────┤
  │ Security        │ Block Write/Edit for read-only agents          │
  │ Cost control    │ Block Agent tool (sub-agents are expensive)    │
  │ Safety          │ Deny Bash commands containing "rm" or "sudo"   │
  │ Multi-tenant    │ Different users get different tool permissions  │
  └─────────────────┴────────────────────────────────────────────────┘

DESIGN DECISION — Callback vs blacklist:
  Use disallowed_tools when you know the exact tool names to block.
  Use can_use_tool when you need to inspect the INPUT (e.g., block
  "rm" commands but allow other Bash commands). You can use both
  together — disallowed_tools is checked by the SDK first, then
  can_use_tool is called for everything else.

HOW THIS CONNECTS TO agent.py:
  PermissionAgent inherits from Agent and overrides _build_options()
  to pass can_use_tool and disallowed_tools to ClaudeAgentOptions.
  These are SDK-native features — we just expose them as fields.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, Optional

# ─── SDK Imports ───
from claude_agent_sdk.types import ClaudeAgentOptions

# ─── Our imports ───
import Agent
import resolve_model


# ─── PermissionAgent: callback + blacklist tool control ───

@dataclass
class PermissionAgent(Agent):
    """
    Agent with programmatic tool permission control.

    Example — Custom callback (inspect tool input):
        async def my_permission_check(tool_name, tool_input):
            # Block destructive Bash commands
            if tool_name == "Bash" and "rm " in tool_input.get("command", ""):
                return {"result": "deny", "message": "Destructive commands not allowed"}
            # Allow everything else
            return {"result": "allow"}

        agent = PermissionAgent(
            allowed_tools=["Read", "Write", "Bash"],
            can_use_tool=my_permission_check,
        )

    Example — Simple blacklist (block by name):
        agent = PermissionAgent(
            allowed_tools=["Read", "Write", "Edit", "Bash", "Agent"],
            disallowed_tools=["Agent", "Write"],  # Block these two
        )
        # Claude can use Read, Edit, Bash but NOT Agent or Write

    Example — Both together:
        agent = PermissionAgent(
            allowed_tools=["Read", "Write", "Bash"],
            disallowed_tools=["Write"],            # Always block Write
            can_use_tool=check_bash_safety,         # Inspect Bash commands
        )
    """

    # ─── Configuration ───

    can_use_tool: Optional[Callable] = None
    """Async callback called before every tool use.
    Signature: async (tool_name: str, tool_input: dict) → dict
    Return: {"result": "allow"} or {"result": "deny", "message": "reason"}
    Claude sees the denial message and adjusts its behavior."""

    disallowed_tools: list[str] = field(default_factory=list)
    """Simple tool blacklist. Tool names in this list are always denied
    by the SDK before can_use_tool is even called. Use this for tools
    you NEVER want this agent to call, regardless of input."""

    # ─────────────────────────────────────────────
    # OPTIONS BUILDER (override)
    # ─────────────────────────────────────────────
    # Adds can_use_tool and disallowed_tools to the SDK options.

    def _build_options(self) -> ClaudeAgentOptions:
        """
        Override to pass permission controls to the SDK.

        WHAT'S DIFFERENT FROM base Agent._build_options():
        Two additional fields are passed to ClaudeAgentOptions:
          - can_use_tool: the callback function (if provided)
          - disallowed_tools: the blacklist (if non-empty)
        Everything else is identical to the base Agent.
        """
        # ── Build system prompt config (same as Agent) ──
        system_prompt_config = None
        if self.system_prompt:
            system_prompt_config = {
                "type": "preset",
                "preset": "claude_code",
                "append": self.system_prompt,
            }

        # ── Core options (same as Agent) ──
        opts: dict[str, Any] = {
            "model": resolve_model(self.model),
            "allowed_tools": self.allowed_tools,
            "permission_mode": self.permission_mode,
            "max_turns": self.max_turns,
            "system_prompt": system_prompt_config,
            "include_partial_messages": True,
            "env": self.env,
        }

        # ── Permission-specific options (NEW) ──
        if self.can_use_tool is not None:
            opts["can_use_tool"] = self.can_use_tool    # ← The callback function
        if self.disallowed_tools:
            opts["disallowed_tools"] = self.disallowed_tools  # ← The blacklist

        # ── Pass through other options (same as Agent) ──
        if self.cwd:
            opts["cwd"] = self.cwd
        if self.thinking is not None:
            opts["thinking"] = self.thinking
        if self.effort is not None:
            opts["effort"] = self.effort
        if self.max_budget_usd is not None:
            opts["max_budget_usd"] = self.max_budget_usd
        if self.output_format is not None:
            opts["output_format"] = self.output_format
        if self.hooks is not None:
            opts["hooks"] = self.hooks
        if self.mcp_servers is not None:
            opts["mcp_servers"] = self.mcp_servers
        if self.setting_sources is not None:
            opts["setting_sources"] = self.setting_sources

        return ClaudeAgentOptions(**opts)
