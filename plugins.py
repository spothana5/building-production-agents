"""
Layer 8: Plugin System — Extensibility
=======================================

WHAT THIS DOES:
  Lets you define agent configurations in YAML+Markdown files and load
  them at runtime. This makes agents portable, shareable, and configurable
  without changing Python code.

WHY PLUGINS/AGENT FILES:
  Hardcoding agent config in Python works but doesn't scale:
  - Can't share agent definitions without sharing code
  - Can't let non-programmers configure agents
  - Can't version agent configs separately from framework code

  A plugin file is a Markdown file with YAML frontmatter:
    ---
    name: code-reviewer
    description: Reviews code for quality
    model: sonnet
    tools: Read, Glob, Grep
    effort: high
    ---

    You are a senior code reviewer. Focus on:
    - Security vulnerabilities
    - Performance issues
    - Code clarity

  The YAML section configures the agent. The Markdown body becomes
  the system prompt.

HOW THE SDK HANDLES PLUGINS:
  The SDK has two mechanisms:
  1. `plugins` parameter: loads skill directories (local plugin folders)
  2. `agents` parameter: programmatic agent definitions (dict)

  Our plugin loader reads YAML+MD files and converts them into Agent
  instances. This is similar to how claude-gen-agent's from_subagent_file()
  works.

DESIGN DECISION — YAML vs TOML vs JSON:
  YAML frontmatter in Markdown is the de facto standard for this pattern
  (used by Jekyll, Hugo, Astro, Obsidian, etc.). The Markdown body is
  natural for system prompts because it preserves formatting.

CONNECTS TO NEXT STEP:
  Plugins define agent configs. Layer 9 (logging) records what agents do.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional, Union

import yaml

from agent import Agent


@dataclass
class PluginSpec:
    """
    Parsed plugin specification from a YAML+Markdown file.

    Contains all the fields that can be set in the frontmatter,
    plus the markdown body as the system prompt.
    """
    name: str
    description: str = ""
    model: str = "sonnet"
    tools: list[str] = None
    effort: Optional[str] = None
    max_budget_usd: Optional[float] = None
    permission_mode: str = "default"
    max_turns: int = 100
    system_prompt: str = ""  # From the markdown body

    def __post_init__(self):
        if self.tools is None:
            self.tools = []


class PluginLoader:
    """
    Loads agent definitions from YAML+Markdown files.

    FILE FORMAT:
    A plugin file is a Markdown file (.md) with YAML frontmatter:

        ---
        name: my-agent
        description: What this agent does
        model: sonnet
        tools: Read, Glob, Grep, Bash
        effort: high
        max_budget_usd: 5.0
        ---

        You are a [description of agent role].

        ## Instructions
        1. First, do X
        2. Then do Y
        ...

    SUPPORTED FRONTMATTER FIELDS:
        name (required): Agent identifier
        description: What the agent does
        model: Model alias or full ID (default: sonnet)
        tools: Comma-separated tool names
        effort: Reasoning effort (low/medium/high/max)
        max_budget_usd: Spending cap
        permission_mode: default/acceptEdits/bypassPermissions
        max_turns: Max conversation turns

    USAGE:
        # Load a single plugin
        agent = PluginLoader.load_agent("agents/reviewer.md")
        await agent.run("Review this code")

        # Load with overrides
        agent = PluginLoader.load_agent(
            "agents/reviewer.md",
            model="opus",  # Override the file's model
        )

        # Load all plugins from a directory
        agents = PluginLoader.load_directory("agents/")
        reviewer = agents["code-reviewer"]
        await reviewer.run("Check this file")
    """

    @staticmethod
    def parse_file(filepath: Union[str, Path]) -> PluginSpec:
        """
        Parse a YAML+Markdown file into a PluginSpec.

        HOW PARSING WORKS:
        1. Read the file
        2. Find the YAML frontmatter between --- markers
        3. Parse the YAML into a dict
        4. Everything after the frontmatter is the system prompt
        5. Parse comma-separated tools string into a list

        Args:
            filepath: Path to the .md file

        Returns:
            PluginSpec with all fields populated
        """
        filepath = Path(filepath)
        content = filepath.read_text(encoding="utf-8")

        # Split frontmatter from body
        frontmatter, body = _split_frontmatter(content)

        # Parse YAML frontmatter
        meta = yaml.safe_load(frontmatter) or {}

        # Parse tools (comma-separated string → list)
        tools_raw = meta.get("tools", "")
        if isinstance(tools_raw, str):
            tools = [t.strip() for t in tools_raw.split(",") if t.strip()]
        elif isinstance(tools_raw, list):
            tools = tools_raw
        else:
            tools = []

        return PluginSpec(
            name=meta.get("name", filepath.stem),
            description=meta.get("description", ""),
            model=meta.get("model", "sonnet"),
            tools=tools,
            effort=meta.get("effort"),
            max_budget_usd=meta.get("max_budget_usd"),
            permission_mode=meta.get("permission_mode", "default"),
            max_turns=meta.get("max_turns", 100),
            system_prompt=body.strip(),
        )

    @staticmethod
    def load_agent(filepath: Union[str, Path], **overrides) -> Agent:
        """
        Load an Agent from a plugin file.

        Parses the file, creates an Agent with the spec's config, and
        applies any keyword overrides.

        Args:
            filepath: Path to the .md plugin file
            **overrides: Any Agent field to override (e.g. model="opus")

        Returns:
            Configured Agent instance ready to run()
        """
        spec = PluginLoader.parse_file(filepath)

        # Build Agent kwargs from spec
        kwargs: dict[str, Any] = {
            "model": spec.model,
            "allowed_tools": spec.tools,
            "system_prompt": spec.system_prompt or None,
            "permission_mode": spec.permission_mode,
            "max_turns": spec.max_turns,
            "title": spec.name.upper(),
        }

        if spec.effort:
            kwargs["effort"] = spec.effort
        if spec.max_budget_usd is not None:
            kwargs["max_budget_usd"] = spec.max_budget_usd

        # Apply overrides (user overrides beat file values)
        kwargs.update(overrides)

        return Agent(**kwargs)

    @staticmethod
    def load_directory(dirpath: Union[str, Path]) -> dict[str, Agent]:
        """
        Load all .md plugin files from a directory.

        Returns a dict mapping plugin name → Agent instance.

        Example:
            agents = PluginLoader.load_directory("agents/")
            await agents["reviewer"].run("Check this code")
        """
        dirpath = Path(dirpath)
        agents = {}

        for md_file in sorted(dirpath.glob("*.md")):
            try:
                spec = PluginLoader.parse_file(md_file)
                agents[spec.name] = PluginLoader.load_agent(md_file)
            except Exception as e:
                print(f"  Warning: Failed to load plugin {md_file.name}: {e}")

        return agents


def _split_frontmatter(content: str) -> tuple[str, str]:
    """
    Split a document into YAML frontmatter and body.

    Looks for content between --- markers at the start of the file.

    Returns:
        (frontmatter_string, body_string)
        If no frontmatter found, returns ("", full_content)
    """
    content = content.strip()

    if not content.startswith("---"):
        return "", content

    # Find the closing ---
    end_idx = content.find("---", 3)
    if end_idx == -1:
        return "", content

    frontmatter = content[3:end_idx].strip()
    body = content[end_idx + 3:].strip()

    return frontmatter, body
