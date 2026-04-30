#!/usr/bin/env python3
"""
Tutorial 02 — Model Resolution Demo

Shows resolve_model() handling every input shape:
- aliases (sonnet, opus, haiku)
- aliases with context suffixes ([1m])
- full model IDs (passthrough)
- unknown strings (fallback)

Imports from ../models.py (the project-root source file we're studying).
"""

import sys
from pathlib import Path

# Project root holds the shared models.py.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from models import resolve_model, MODEL_CATALOG


def show(label: str, value: str) -> None:
    resolved = resolve_model(value)
    arrow = "→" if resolved != value else "≡"
    print(f"  {label:30s}  {value!r:35s} {arrow}  {resolved!r}")


def main():
    print("THE CATALOG:")
    for alias, full_id in MODEL_CATALOG.items():
        print(f"  {alias!r:10} → {full_id!r}")
    print()

    print("RESOLUTION EXAMPLES:")
    show("Plain alias",                   "sonnet")
    show("Different alias",               "opus")
    show("Yet another alias",             "haiku")
    show("Alias with suffix",             "sonnet[1m]")
    show("Different alias with suffix",   "opus[1m]")
    show("Full model ID (passthrough)",   "claude-sonnet-4-6")
    show("Full ID with suffix",           "claude-opus-4-6[1m]")
    show("Unknown string (fallback)",     "gpt-4")
    show("Whitespace handling",           "  sonnet  ")
    show("Case-insensitive",              "SONNET")


if __name__ == "__main__":
    main()
