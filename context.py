"""
Context File Injection — Load Project Files into the System Prompt
===================================================================

WHAT THIS DOES:
  Lets you inject the contents of files (CLAUDE.md, API docs, coding
  standards) into the agent's system prompt automatically. Instead of
  copy-pasting file contents into the system_prompt string, you just
  point to the files and they get read and appended.

HOW IT WORKS (step by step):
  1. You specify: context_files=["CLAUDE.md", "docs/api.md"]
  2. Before building SDK options, we read each file's contents
  3. The contents are concatenated with \\n\\n separators
  4. The combined text is appended to your system_prompt
  5. Claude sees: your instructions + all file contents

  If you set system_prompt="Be concise." and context_files=["CLAUDE.md"]:
    Claude receives: "Be concise.\\n\\n[contents of CLAUDE.md]"

WHY THIS MATTERS:
  Real-world agents need project-specific context. A code reviewer needs
  your coding standards. A documentation agent needs your API docs.
  Rather than hardcoding these in the system_prompt string (which gets
  stale), you point to the actual files on disk.

  This is how claude_gen_agent handles CLAUDE.md files — the same pattern.

DESIGN DECISION — Read at build time vs lazy read:
  We read files ONCE when _build_options() is called (at run() time).
  Alternative: read lazily on each query. We chose build-time because:
  - Files are read exactly once per run() — predictable
  - Errors surface immediately, not mid-conversation
  - No file handle management needed

HOW THIS CONNECTS TO agent.py:
  ContextAgent inherits from Agent and overrides _build_options() to
  inject file contents into the system_prompt before the parent builds
  the SDK options dict. Uses the "temporarily modify self.system_prompt"
  trick to avoid duplicating the parent's option-building logic.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Union

# ─── Our imports ───
import Agent


# ─── ContextAgent: auto-injects file contents into system prompt ───

@dataclass
class ContextAgent(Agent):
    """
    Agent with automatic context file injection.

    Reads files and appends their contents to the system prompt.
    Useful for injecting CLAUDE.md, API docs, coding standards, etc.

    Example — Basic usage:
        agent = ContextAgent(
            model="sonnet",
            allowed_tools=["Read", "Write"],
            system_prompt="You are a code assistant.",
            context_files=["CLAUDE.md", "docs/api_reference.md"],
        )
        await agent.run("Refactor the auth module")
        # Claude sees: "You are a code assistant." + contents of both files

    Example — Context files only (no system_prompt):
        agent = ContextAgent(
            model="sonnet",
            context_files=["CLAUDE.md"],
        )
        # Claude sees: Claude Code default prompt + contents of CLAUDE.md

    HOW THIS INTEGRATES:
    We override _build_options() to read the files, temporarily prepend
    them to self.system_prompt, call super()._build_options() to build
    the full SDK options, then restore self.system_prompt to its original
    value (so run() can be called multiple times without duplication).
    """

    # ─── Configuration ───

    context_files: Optional[list[Union[str, Path]]] = None
    """List of file paths to read and append to the system prompt.
    Paths can be absolute ("/path/to/file.md") or relative to cwd.
    Files that don't exist or can't be read are skipped with a warning
    (they don't crash the agent)."""

    # ─────────────────────────────────────────────
    # FILE READING
    # ─────────────────────────────────────────────

    def _read_context_files(self) -> str:
        """
        Read all context files and concatenate their contents.

        Returns:
            Combined file contents separated by \\n\\n.
            Empty string if no context_files or all files fail.

        Error handling:
            Files that don't exist or can't be read print a warning
            but don't raise — the agent still runs without them.
            This is intentional: missing docs shouldn't block the agent.
        """
        if not self.context_files:
            return ""

        parts = []
        for filepath in self.context_files:
            path = Path(filepath)
            try:
                content = path.read_text(encoding="utf-8")  # ← Read entire file
                parts.append(content)
            except FileNotFoundError:
                print(f"  Warning: Context file not found: {filepath}")
            except Exception as e:
                print(f"  Warning: Failed to read {filepath}: {e}")

        return "\n\n".join(parts)  # ← Separate files with blank line

    # ─────────────────────────────────────────────
    # OPTIONS BUILDER (override)
    # ─────────────────────────────────────────────
    # The trick: temporarily modify self.system_prompt, call super(),
    # then restore. This avoids duplicating the parent's logic.

    def _build_options(self):
        """
        Override to inject context file contents into system prompt.

        HOW IT WORKS:
          Step 1: Read all context files into a string
          Step 2: Combine with existing system_prompt
          Step 3: Call super()._build_options() (parent handles SDK format)
          Step 4: Restore original system_prompt (for reuse)

        KEY CONCEPT — the temporary modification pattern:
        We temporarily set self.system_prompt to the combined value,
        let the parent build options (it reads self.system_prompt),
        then restore it. This way we don't need to duplicate the
        parent's system_prompt → dict conversion logic.
        """
        # Step 1: Read context files
        context_text = self._read_context_files()

        if context_text:
            # Step 2: Combine with existing system_prompt
            original_prompt = self.system_prompt  # ← Save original

            if self.system_prompt:
                self.system_prompt = f"{self.system_prompt}\n\n{context_text}"
            else:
                self.system_prompt = context_text

            # Step 3: Let parent build full options dict
            options = super()._build_options()

            # Step 4: Restore original (so run() can be called again)
            self.system_prompt = original_prompt

            return options

        # No context files → just use parent's logic unchanged
        return super()._build_options()
