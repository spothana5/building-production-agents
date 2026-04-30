#!/usr/bin/env python3
"""
Tutorial 19 — Syntax Highlighting Demo

Show pygments-based formatting of tool input by language.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from highlighting import highlight_tool_input, highlight_code


SAMPLES = [
    ("Bash", {"command": "ls -la /tmp"}, "Bash"),
    ("Python script", {"file_path": "/tmp/x.py", "content": "def hi():\n    return 'hello'\n"}, "Write"),
    ("JSON tool input", {"data": {"a": 1, "b": [2, 3]}}, "AnyTool"),
]


def main():
    for label, tool_input, tool_name in SAMPLES:
        print(f"\n── {label} ──")
        print(highlight_tool_input(tool_input, tool_name))


if __name__ == "__main__":
    main()
