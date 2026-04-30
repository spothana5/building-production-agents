"""
Layer 1: Model Catalog & Resolution
====================================

WHAT THIS DOES:
  Translates friendly model names ("sonnet") into the full IDs the SDK
  needs ("claude-sonnet-4-6"). This is a pure function with no side effects.

WHY IT'S SEPARATE:
  Model resolution is used by every other layer. Keeping it isolated means
  we can extend it (add providers, new models) without touching agent logic.

HOW THE SDK USES MODEL IDS:
  When you create ClaudeAgentOptions(model="claude-sonnet-4-6"), the SDK
  sends that exact string to the API. The API rejects unknown model IDs.
  So we need to map aliases → valid IDs.

DESIGN DECISION:
  We use a flat dict (alias → ID) instead of the nested per-provider dict
  that claude-gen-agent uses. This is simpler for Phase 1. When you need
  Bedrock/Vertex support, you'd expand this to:
    MODEL_CATALOG = {"sonnet": {"anthropic": "...", "bedrock": "...", ...}}
"""

# ─── The Catalog ───
# Each entry: alias → full model ID for the Anthropic API.
# These are the models available as of 2025. Update as new ones ship.
MODEL_CATALOG: dict[str, str] = {
    "opus":   "claude-opus-4-6",
    "sonnet": "claude-sonnet-4-6",
    "haiku":  "claude-haiku-4-5-20251001",
}


def resolve_model(model: str) -> str:
    """
    Resolve a model alias to its full SDK model ID.

    Args:
        model: Either an alias ("sonnet", "opus", "haiku"),
               a full model ID ("claude-sonnet-4-6"),
               or an alias with suffix ("sonnet[1m]" for 1M context).

    Returns:
        The full model ID string the SDK expects.

    Examples:
        >>> resolve_model("sonnet")
        'claude-sonnet-4-6'

        >>> resolve_model("opus[1m]")
        'claude-opus-4-6[1m]'

        >>> resolve_model("claude-sonnet-4-6")
        'claude-sonnet-4-6'

    HOW IT WORKS:
    1. Strip any [suffix] (like [1m]) from the end
    2. Look up the base name in MODEL_CATALOG
    3. If found, use the catalog value; if not, assume it's already a full ID
    4. Re-attach the suffix
    """
    model = model.strip()

    # Step 1: Detect and strip [suffix]
    suffix = ""
    if model.endswith("]"):
        bracket_idx = model.rfind("[")
        if bracket_idx != -1:
            suffix = model[bracket_idx:]   # e.g. "[1m]"
            model = model[:bracket_idx]    # e.g. "sonnet"

    # Step 2: Catalog lookup (case-insensitive)
    resolved = MODEL_CATALOG.get(model.lower(), model)

    # Step 3: Re-attach suffix and return
    return resolved + suffix
