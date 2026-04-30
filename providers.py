"""
Multi-Provider Model Resolution (Anthropic + Bedrock + Vertex)
===============================================================

WHAT THIS DOES:
  Translates model aliases ("sonnet") into provider-specific model IDs.
  Each cloud provider uses a different string for the same model:

  ┌─────────┬──────────────────────────────┬─────────────────────────────────┬────────────────────────┐
  │ Alias   │ Anthropic (direct API)       │ AWS Bedrock                     │ Google Vertex AI       │
  ├─────────┼──────────────────────────────┼─────────────────────────────────┼────────────────────────┤
  │ opus    │ claude-opus-4-6              │ anthropic.claude-opus-4-6-v1    │ claude-opus-4-6        │
  │ sonnet  │ claude-sonnet-4-6            │ anthropic.claude-sonnet-4-6     │ claude-sonnet-4-6      │
  │ haiku   │ claude-haiku-4-5-20251001    │ anthropic.claude-haiku-...-v1:0 │ claude-haiku-4-5@...   │
  └─────────┴──────────────────────────────┴─────────────────────────────────┴────────────────────────┘

HOW PROVIDER DETECTION WORKS (priority order):
  1. EXPLICIT:  provider="bedrock" passed to the function
  2. ENV VAR:   CLAUDE_CODE_USE_BEDROCK=1 or CLAUDE_CODE_USE_VERTEX=1
  3. DEFAULT:   Falls back to Anthropic API

BEDROCK CROSS-REGION INFERENCE:
  AWS Bedrock supports cross-region inference. The model ID gets a
  region prefix:
    "us.anthropic.claude-sonnet-4-6"   (US region)
    "eu.anthropic.claude-sonnet-4-6"   (EU region)

  How the prefix is determined:
    1. Explicit: bedrock_region="us" passed to the function
    2. Auto-detect: AWS_REGION env var → extract continent prefix
       "us-west-2" → "us"
       "eu-west-1" → "eu"
    3. None: no prefix applied

  KEY CONCEPT: Cross-region IDs work even when the model IS available
  in your region directly. So it's safe to always apply the prefix.

DESIGN DECISION — Nested dict vs flat dict:
  models.py uses a flat dict: {"sonnet": "claude-sonnet-4-6"} (Anthropic only).
  This module uses a nested dict: {"sonnet": {"anthropic": "...", "bedrock": "..."}}.
  The nested structure is necessary because each provider has different IDs.
  We keep models.py simple (flat) for educational purposes and use this
  module (nested) for production multi-provider support.
"""

import os
from typing import Optional


# ─── Provider Constants ───
# Use these instead of raw strings to avoid typos.
PROVIDER_ANTHROPIC = "anthropic"
PROVIDER_BEDROCK = "bedrock"
PROVIDER_VERTEX = "vertex"


# ─── The Catalog ───
# Nested dict: alias → {provider → full model ID}.
# When the SDK needs a model ID, we look up:
#   MULTI_PROVIDER_CATALOG["sonnet"]["bedrock"] → "anthropic.claude-sonnet-4-6"
#
# Each provider uses a different naming convention:
# - Anthropic: simple names ("claude-sonnet-4-6")
# - Bedrock: prefixed with "anthropic." and version suffix
# - Vertex: Anthropic-like but with @ for date versions

MULTI_PROVIDER_CATALOG: dict[str, dict[str, str]] = {
    "opus": {
        PROVIDER_ANTHROPIC: "claude-opus-4-6",
        PROVIDER_BEDROCK: "anthropic.claude-opus-4-6-v1",
        PROVIDER_VERTEX: "claude-opus-4-6",
    },
    "sonnet": {
        PROVIDER_ANTHROPIC: "claude-sonnet-4-6",
        PROVIDER_BEDROCK: "anthropic.claude-sonnet-4-6",
        PROVIDER_VERTEX: "claude-sonnet-4-6",
    },
    "haiku": {
        PROVIDER_ANTHROPIC: "claude-haiku-4-5-20251001",
        PROVIDER_BEDROCK: "anthropic.claude-haiku-4-5-20251001-v1:0",
        PROVIDER_VERTEX: "claude-haiku-4-5@20251001",
    },
}


# ─── Provider Detection ───
# Checks environment variables to determine which cloud provider to use.

def detect_provider(env: Optional[dict[str, str]] = None) -> str:
    """
    Detect the cloud provider from environment variables.

    Checks CLAUDE_CODE_USE_BEDROCK and CLAUDE_CODE_USE_VERTEX.
    Falls back to Anthropic if neither is set.

    Args:
        env: Optional extra env vars (merged with os.environ).
             Extra vars take precedence over os.environ.

    Returns:
        One of PROVIDER_ANTHROPIC, PROVIDER_BEDROCK, PROVIDER_VERTEX.

    HOW IT WORKS:
    1. Merge os.environ with any extra env vars (extra wins on conflicts)
    2. Check if CLAUDE_CODE_USE_BEDROCK is set to "1"
    3. Check if CLAUDE_CODE_USE_VERTEX is set to "1"
    4. Default to Anthropic
    """
    merged = {**os.environ, **(env or {})}                         # ← Extra vars override os.environ

    if merged.get("CLAUDE_CODE_USE_BEDROCK", "").strip() == "1":   # ← Check Bedrock flag
        return PROVIDER_BEDROCK
    if merged.get("CLAUDE_CODE_USE_VERTEX", "").strip() == "1":    # ← Check Vertex flag
        return PROVIDER_VERTEX
    return PROVIDER_ANTHROPIC                                       # ← Default: direct API


# ─── Model Resolution ───
# The main function: alias + provider → full model ID.

def resolve_model_for_provider(
    model: str,
    provider: Optional[str] = None,
    bedrock_region: Optional[str] = None,
    env: Optional[dict[str, str]] = None,
) -> str:
    """
    Resolve a model alias to a provider-specific model ID.

    HOW IT WORKS (step by step):
      1. Detect provider (explicit, env var, or default Anthropic)
      2. Strip [1m] suffix if present (will re-attach later)
      3. Look up alias in MULTI_PROVIDER_CATALOG for this provider
      4. If not found, assume the string is already a full model ID
      5. Re-attach [1m] suffix
      6. For Bedrock: apply cross-region prefix if applicable

    Args:
        model: Alias ("sonnet") or full model ID ("claude-sonnet-4-6")
        provider: Override provider. None = auto-detect from env vars
        bedrock_region: Bedrock cross-region prefix ("us", "eu", etc).
                       None = auto-detect from AWS_REGION env var
        env: Extra environment variables (merged with os.environ)

    Returns:
        Fully resolved model ID ready for the SDK.

    Examples:
        >>> resolve_model_for_provider("sonnet")
        'claude-sonnet-4-6'

        >>> resolve_model_for_provider("sonnet", provider="bedrock", bedrock_region="us")
        'us.anthropic.claude-sonnet-4-6'

        >>> resolve_model_for_provider("opus[1m]")
        'claude-opus-4-6[1m]'

        >>> resolve_model_for_provider("claude-sonnet-4-6")  # Already full ID
        'claude-sonnet-4-6'
    """
    model = model.strip()
    if not model:
        return model

    # ── Step 1: Detect provider ──
    provider = provider or detect_provider(env)

    # ── Step 2: Strip [1m] suffix ──
    # "sonnet[1m]" → base="sonnet", suffix="[1m]"
    # We resolve the base, then re-attach the suffix at the end.
    suffix = ""
    if model.endswith("]"):
        bracket_idx = model.rfind("[")
        if bracket_idx != -1:
            suffix = model[bracket_idx:]       # ← e.g. "[1m]"
            model = model[:bracket_idx]        # ← e.g. "sonnet"

    # ── Step 3: Catalog lookup ──
    # Check if the (lowercased) model is a known alias.
    # If found, use the provider-specific ID from the catalog.
    # If not found, assume the user passed a full model ID already.
    base_lower = model.lower()
    if base_lower in MULTI_PROVIDER_CATALOG:
        resolved = MULTI_PROVIDER_CATALOG[base_lower].get(provider, model)
    else:
        resolved = model                       # ← Not an alias, use as-is

    # ── Step 4: Re-attach suffix ──
    resolved = resolved + suffix

    # ── Step 5: Apply Bedrock cross-region prefix ──
    # Only for Bedrock provider. Prepends "us." or "eu." etc. to the model ID.
    # KEY CONCEPT: Cross-region IDs work even in the model's home region,
    # so it's safe to always apply the prefix when we have a region.
    if provider == PROVIDER_BEDROCK:
        region = bedrock_region
        if region is None:
            # Auto-detect from AWS_REGION or AWS_DEFAULT_REGION
            merged = {**os.environ, **(env or {})}
            aws_region = (
                merged.get("AWS_REGION", "")
                or merged.get("AWS_DEFAULT_REGION", "")
            )
            if aws_region:
                region = aws_region.split("-")[0]   # ← "us-west-2" → "us"

        # Apply prefix if we have a region and it's not already prefixed
        if region and not resolved.startswith(f"{region}."):
            resolved = f"{region}.{resolved}"      # ← "us.anthropic.claude-sonnet-4-6"

    return resolved
