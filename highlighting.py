"""
Syntax Highlighting for Tool Output — Colorized Terminal Display
=================================================================

WHAT THIS DOES:
  Applies syntax highlighting (colors) to tool input/output in the
  terminal. When Claude calls Bash, Read, or Write tools, the input
  is colorized to make code structure visible at a glance.

TOOL → LEXER MAPPING:
  ┌──────────────┬─────────────────┬────────────────────────────────┐
  │ Tool name    │ Lexer used      │ What gets highlighted          │
  ├──────────────┼─────────────────┼────────────────────────────────┤
  │ Bash         │ BashLexer       │ The "command" field            │
  │ Read         │ JsonLexer       │ The full input dict as JSON    │
  │ Write        │ Auto-detect     │ The "content" field, lexer     │
  │              │ from filename   │ chosen from file_path extension│
  │ Edit         │ Auto-detect     │ Same as Write                  │
  │ (any other)  │ JsonLexer       │ The full input dict as JSON    │
  └──────────────┴─────────────────┴────────────────────────────────┘

HOW PYGMENTS WORKS (the pipeline):
  source code → Lexer (tokenizes) → Formatter (colorizes) → ANSI string

  1. Lexer: Breaks code into tokens (keywords, strings, operators, etc.)
     BashLexer recognizes: if, then, for, |, $VAR, "strings"
     PythonLexer recognizes: def, class, import, decorators

  2. TerminalFormatter: Converts tokens into ANSI escape codes
     that make text colored in the terminal.
     Example: "\\033[32mdef\\033[0m" → "def" in green

GRACEFUL DEGRADATION:
  If Pygments is not installed (`pip install pygments`), all highlighting
  functions return plain text. No crash, no ImportError — just no colors.
  This is done with a try/except around the import.

DEPENDENCY:
  pip install pygments  (included in our requirements.txt / pyproject.toml)
"""

from typing import Optional


# ─── Pygments Import Guard ───
# We try to import Pygments. If it's not installed, we set HAS_PYGMENTS=False
# and all highlighting functions return plain text. This means the agent
# works fine without Pygments — you just don't get colors.

try:
    from pygments import highlight as pygments_highlight
    from pygments.lexers import (
        BashLexer,                  # For shell commands
        PythonLexer,                # For .py files
        JsonLexer,                  # For JSON (default for unknown tools)
        YamlLexer,                  # For .yaml/.yml files
        MarkdownLexer,              # For .md files
        get_lexer_by_name,          # Look up lexer by language name
        get_lexer_for_filename,     # Look up lexer by file extension
    )
    from pygments.formatters import TerminalFormatter  # ANSI escape code output

    HAS_PYGMENTS = True
except ImportError:
    HAS_PYGMENTS = False  # ← Pygments not installed, all functions return plain text


# ─────────────────────────────────────────────
# MAIN API: highlight tool input
# ─────────────────────────────────────────────

def highlight_tool_input(tool_name: str, tool_input: dict) -> str:
    """
    Syntax-highlight a tool's input based on the tool name.

    Args:
        tool_name: SDK tool name ("Bash", "Read", "Write", etc.)
        tool_input: The tool's input dict (parsed from the JSON stream)

    Returns:
        Highlighted string with ANSI color codes, or plain text
        if Pygments is not installed.

    HOW IT DECIDES WHAT LEXER TO USE:
    1. Bash → highlight the "command" field as shell script
    2. Read/Write/Edit → try to detect language from the file_path extension
    3. Anything else → format the input as JSON and highlight that
    """
    # ── Fallback: no Pygments installed ──
    if not HAS_PYGMENTS:
        import json
        return json.dumps(tool_input, indent=2)

    # ── Bash: highlight the command as shell script ──
    if tool_name == "Bash":
        code = tool_input.get("command", "")
        return _highlight(code, BashLexer())

    # ── Read/Write/Edit: detect language from file extension ──
    elif tool_name in ("Read", "Write", "Edit"):
        file_path = tool_input.get("file_path", "")

        if tool_name == "Write":
            # For Write, highlight the content field (the actual code being written)
            content = tool_input.get("content", "")
            lexer = _lexer_for_file(file_path)
            return _highlight(content, lexer) if lexer else content
        else:
            # For Read/Edit, highlight the full input as JSON
            import json
            return _highlight(json.dumps(tool_input, indent=2), JsonLexer())

    # ── Default: format as highlighted JSON ──
    else:
        import json
        text = json.dumps(tool_input, indent=2)
        return _highlight(text, JsonLexer())


# ─────────────────────────────────────────────
# GENERIC CODE HIGHLIGHTING
# ─────────────────────────────────────────────

def highlight_code(code: str, language: str = "python") -> str:
    """
    Highlight a code string with the given language.

    Args:
        code: Source code to highlight
        language: Language name (python, bash, json, yaml, javascript, etc.)
                 Must be a name Pygments recognizes.

    Returns:
        Highlighted string with ANSI codes, or plain text if Pygments
        is not installed or language is not recognized.
    """
    if not HAS_PYGMENTS:
        return code  # ← No Pygments, return as-is

    try:
        lexer = get_lexer_by_name(language)  # ← Look up by name
        return _highlight(code, lexer)
    except Exception:
        return code  # ← Unknown language, return as-is


# ─────────────────────────────────────────────
# INTERNAL HELPERS
# ─────────────────────────────────────────────

def _highlight(text: str, lexer) -> str:
    """
    Apply Pygments highlighting with the terminal formatter.

    The TerminalFormatter produces ANSI escape codes that colorize
    text in the terminal. Example output:
      "\\033[32mdef\\033[0m \\033[34mhello\\033[0m()"
    The terminal interprets these codes as colors.
    """
    try:
        return pygments_highlight(text, lexer, TerminalFormatter())
    except Exception:
        return text  # ← If highlighting fails for any reason, return plain text


def _lexer_for_file(filepath: str):
    """
    Get the appropriate Pygments lexer for a file path.

    HOW IT WORKS:
    1. Try Pygments' built-in get_lexer_for_filename() — it knows
       hundreds of file extensions (.py, .js, .rs, .go, etc.)
    2. If that fails, fall back to our manual mapping for common types
    3. If nothing matches, return None (caller uses plain text)

    Returns:
        A Pygments Lexer instance, or None if we can't determine the language.
    """
    if not HAS_PYGMENTS:
        return None

    try:
        return get_lexer_for_filename(filepath)  # ← Pygments knows 300+ extensions
    except Exception:
        # ── Manual fallbacks for common types ──
        if filepath.endswith(".py"):
            return PythonLexer()
        elif filepath.endswith(".sh") or filepath.endswith(".bash"):
            return BashLexer()
        elif filepath.endswith(".json"):
            return JsonLexer()
        elif filepath.endswith(".yaml") or filepath.endswith(".yml"):
            return YamlLexer()
        elif filepath.endswith(".md"):
            return MarkdownLexer()
        return None  # ← Unknown file type
