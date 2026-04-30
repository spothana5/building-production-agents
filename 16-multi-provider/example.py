#!/usr/bin/env python3
"""
Tutorial 16 — Multi-Provider Demo

Shows the cross-provider model resolution: same alias, different IDs
depending on which cloud you target.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from providers import (
    PROVIDER_ANTHROPIC,
    PROVIDER_BEDROCK,
    PROVIDER_VERTEX,
    resolve_model_for_provider,
)


def main():
    print("CROSS-PROVIDER MODEL RESOLUTION:")
    print()
    for alias in ["sonnet", "opus", "haiku"]:
        print(f"  {alias!r}:")
        for provider in [PROVIDER_ANTHROPIC, PROVIDER_BEDROCK, PROVIDER_VERTEX]:
            resolved = resolve_model_for_provider(alias, provider)
            print(f"    {provider:12s} → {resolved}")
        print()


if __name__ == "__main__":
    main()
