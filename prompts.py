"""
Advanced System Prompt Control — String, Dict, or None
=======================================================

WHAT THIS DOES:
  Extends the base Agent to accept system_prompt as three types:

  ┌──────────┬────────────────────────────────────────────────────────┐
  │ Type     │ What happens                                          │
  ├──────────┼────────────────────────────────────────────────────────┤
  │ str      │ Your text gets APPENDED to Claude Code's built-in     │
  │          │ prompt. Claude sees: base prompt + your text.          │
  │          │ SDK format: {"type":"preset","preset":"claude_code",   │
  │          │              "append":"your text"}                     │
  ├──────────┼────────────────────────────────────────────────────────┤
  │ dict     │ Passed DIRECTLY to the SDK. You control everything.   │
  │          │ Use this when you need a completely custom prompt or   │
  │          │ a different preset than "claude_code".                 │
  ├──────────┼────────────────────────────────────────────────────────┤
  │ None     │ Uses Claude Code's default prompt with no additions.  │
  │          │ Good for basic tasks that don't need custom context.   │
  └──────────┴────────────────────────────────────────────────────────┘

HOW THE SDK EXPECTS SYSTEM PROMPTS:
  The SDK does NOT accept a plain string for system_prompt.
  It expects a dict like:
    {"type": "preset", "preset": "claude_code", "append": "your text"}

  This means: start with Claude Code's built-in prompt (which includes
  tool instructions, safety rules, etc.), then append your custom text.
  The base Agent auto-converts strings to this format. This module
  adds dict support so you can bypass the preset entirely.

WHY DICT MODE:
  String mode always appends to the Claude Code preset. But sometimes
  you need to:
  - Use a completely custom system prompt (no Claude Code base)
  - Use a different preset
  - Control the exact structure of the prompt dict
  - Pass SDK-specific prompt fields that the string shortcut can't express

DESIGN DECISION — Why support both str and dict:
  str is convenient for 90% of cases (just add instructions to Claude Code).
  dict is necessary for the other 10% (full control). Rather than forcing
  everyone to learn the dict format, we auto-convert strings and let power
  users pass dicts when they need to.

HOW THIS CONNECTS TO agent.py:
  AdvancedPromptAgent inherits from Agent and overrides _build_options()
  to handle the str/dict/None type checking. Also integrates context_files
  so you can combine dict prompts with file injection.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Union

# ─── SDK Imports ───
from claude_agent_sdk.types import ClaudeAgentOptions

# ─── Our imports ───
import Agent
import resolve_model


# ─── AdvancedPromptAgent: str + dict + None prompt support ───

@dataclass
class AdvancedPromptAgent(Agent):
    """
    Agent with full system prompt control (string, dict, or None).

    Extends Agent to accept system_prompt as any of the three types,
    and integrates context_files injection for all modes.

    Example — String mode (simple, most common):
        agent = AdvancedPromptAgent(
            system_prompt="You are a code reviewer. Focus on security.",
        )
        # SDK receives: {"type":"preset","preset":"claude_code","append":"You are a..."}

    Example — Dict mode (full control):
        agent = AdvancedPromptAgent(
            system_prompt={
                "type": "preset",
                "preset": "claude_code",
                "append": "Focus only on security vulnerabilities."
            },
        )
        # SDK receives: exactly that dict, unchanged

    Example — None (defaults):
        agent = AdvancedPromptAgent(system_prompt=None)
        # SDK receives: None → Claude Code uses its default prompt

    Example — With context files:
        agent = AdvancedPromptAgent(
            system_prompt="You are a code assistant.",
            context_files=["CLAUDE.md", "docs/standards.md"],
        )
        # SDK receives: preset + "You are a...\n\n[CLAUDE.md contents]\n\n[standards contents]"
    """

    # ─── Configuration ───
    # Override parent type to accept str | dict | None
    system_prompt: Union[str, dict, None] = None
    """System prompt configuration:
    - str: auto-wrapped with Claude Code preset + append
    - dict: passed directly to SDK (full control)
    - None: use Claude Code defaults, no additions"""

    context_files: Optional[list[Union[str, Path]]] = None
    """Files to read and inject into the system prompt.
    Contents are appended to the "append" field (for preset dicts)
    or to the string (for str prompts)."""

    # ─────────────────────────────────────────────
    # CONTEXT FILE READING
    # ─────────────────────────────────────────────

    def _read_context_files(self) -> str:
        """
        Read context files and return concatenated contents.

        Returns empty string if no files or all fail. Prints warnings
        for files that can't be read but doesn't crash.
        """
        if not self.context_files:
            return ""
        parts = []
        for fp in self.context_files:
            try:
                parts.append(Path(fp).read_text(encoding="utf-8"))
            except Exception as e:
                print(f"  Warning: Failed to read context file {fp}: {e}")
        return "\n\n".join(parts)

    # ─────────────────────────────────────────────
    # OPTIONS BUILDER (override)
    # ─────────────────────────────────────────────
    # Handles all three system_prompt types + context file merging.

    def _build_options(self) -> ClaudeAgentOptions:
        """
        Build SDK options with advanced prompt handling.

        Handles three cases for system_prompt type:

        CASE 1 — str:
          Wrap in preset dict, append context files to the string.
          Result: {"type":"preset","preset":"claude_code","append":"str + context"}

        CASE 2 — dict:
          Use as-is. If it's a preset type AND we have context files,
          merge context into the existing "append" field.
          Result: the user's dict with context appended

        CASE 3 — None:
          If we have context files, create a preset dict with just context.
          If no context files either, pass None (pure defaults).
          Result: preset + context, or None

        KEY CONCEPT — Merging context into a dict's "append" field:
        When the user passes a dict like:
          {"type":"preset","preset":"claude_code","append":"Be concise."}
        and has context_files=["CLAUDE.md"], we produce:
          {"type":"preset","preset":"claude_code","append":"Be concise.\n\n[CLAUDE.md contents]"}
        This preserves the user's dict structure while adding file contents.
        """
        context_text = self._read_context_files()

        # ── CASE 1: String prompt ──
        # Auto-wrap in Claude Code preset dict, merge context
        if isinstance(self.system_prompt, str):
            append_text = self.system_prompt
            if context_text:
                append_text = f"{append_text}\n\n{context_text}"  # ← Add file contents
            system_prompt_config = {
                "type": "preset",
                "preset": "claude_code",
                "append": append_text,
            }

        # ── CASE 2: Dict prompt (full control) ──
        # Use as-is, but merge context into "append" if it's a preset type
        elif isinstance(self.system_prompt, dict):
            system_prompt_config = dict(self.system_prompt)  # ← Copy to avoid mutation
            if context_text and system_prompt_config.get("type") == "preset":
                # Merge context into the "append" field of the preset
                existing = system_prompt_config.get("append", "")
                system_prompt_config["append"] = (
                    f"{existing}\n\n{context_text}" if existing else context_text
                )

        # ── CASE 3: None (use defaults) ──
        elif self.system_prompt is None:
            if context_text:
                # No user prompt but we have context files → create preset with context
                system_prompt_config = {
                    "type": "preset",
                    "preset": "claude_code",
                    "append": context_text,
                }
            else:
                system_prompt_config = None  # ← Pure defaults, no additions

        else:
            system_prompt_config = None

        # ── Build full options dict ──
        # Same as Agent._build_options() but with our system_prompt_config
        opts: dict[str, Any] = {
            "model": resolve_model(self.model),
            "allowed_tools": self.allowed_tools,
            "permission_mode": self.permission_mode,
            "max_turns": self.max_turns,
            "system_prompt": system_prompt_config,      # ← Our computed value
            "include_partial_messages": True,
            "env": self.env,
        }

        # ── Conditional options (same as Agent) ──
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
