"""
Layer 7: Structured Output — JSON Schema Validation
====================================================

WHAT THIS DOES:
  Forces Claude to return output that conforms to a specific JSON schema.
  Instead of free-form text, you get predictable, parseable data.

HOW IT WORKS IN THE SDK:
  The SDK has an `output_format` parameter in ClaudeAgentOptions.
  When set, it tells Claude: "Your final response must be valid JSON
  matching this schema."

  The SDK validates the output against the schema. If Claude's output
  doesn't match, it gets a correction prompt and tries again.

  ClaudeAgentOptions(
      output_format={
          "type": "json_schema",
          "json_schema": {
              "name": "analysis_result",
              "schema": { ... JSON Schema ... }
          }
      }
  )

WHY STRUCTURED OUTPUT MATTERS:
  - Programmatic consumption: downstream code can parse the result
  - Consistency: every run produces the same shape of data
  - Validation: malformed outputs are caught automatically
  - Integration: easy to feed into databases, APIs, UIs

DESIGN DECISION:
  We provide a StructuredAgent that extends Agent with:
  1. A schema field (accepts a Python dict as JSON Schema)
  2. A parsed_result property that returns the validated JSON
  3. Helper class methods for common schema patterns

CONNECTS TO NEXT STEP:
  Structured output defines WHAT the agent produces. Layer 8 (plugins)
  defines HOW you can extend the agent's capabilities.
"""

import json
from dataclasses import dataclass, field
from typing import Any, Optional

from agent import Agent


@dataclass
class StructuredAgent(Agent):
    """
    Agent that returns structured JSON output.

    Extends Agent with output_format configuration and result parsing.

    Example — Define a schema:
        agent = StructuredAgent(
            model="sonnet",
            allowed_tools=["Read", "Glob"],
            schema_name="file_analysis",
            schema={
                "type": "object",
                "properties": {
                    "summary": {"type": "string"},
                    "file_count": {"type": "integer"},
                    "languages": {
                        "type": "array",
                        "items": {"type": "string"}
                    }
                },
                "required": ["summary", "file_count", "languages"]
            }
        )
        await agent.run("Analyze this project")

        # Access parsed result
        data = agent.parsed_result
        print(data["summary"])
        print(f"Found {data['file_count']} files")

    HOW THE SCHEMA IS PASSED TO THE SDK:
    The schema dict you provide is wrapped in the format the SDK expects:
        {
            "type": "json_schema",
            "json_schema": {
                "name": "<schema_name>",
                "schema": <your schema dict>
            }
        }
    """

    schema: Optional[dict[str, Any]] = None
    """JSON Schema that the output must conform to."""

    schema_name: str = "agent_output"
    """Name for the schema (used in SDK output_format config)."""

    # ── Result (populated after run()) ──
    parsed_result: Optional[dict[str, Any]] = field(default=None, init=False)
    """Parsed JSON result. Set after run() if schema was provided."""

    def _build_options(self):
        """
        Override to inject output_format into SDK options.

        Sets self.output_format (from base Agent) so _build_options()
        picks it up and passes it to ClaudeAgentOptions.
        """
        if self.schema:
            self.output_format = {
                "type": "json_schema",
                "json_schema": {
                    "name": self.schema_name,
                    "schema": self.schema,
                }
            }
        return super()._build_options()

    def _handle_result_message(self, msg, state) -> None:
        """
        Override to parse JSON from the final result.

        After the base class handles metrics display, we attempt to
        parse the result content as JSON matching our schema.
        """
        # Let parent handle metrics display
        super()._handle_result_message(msg, state)

        # Try to parse JSON from the result
        if self.schema and msg.content:
            for block in msg.content:
                if hasattr(block, "text") and block.text:
                    try:
                        self.parsed_result = json.loads(block.text)
                        print(f"\n  Structured output parsed successfully.")
                        return
                    except json.JSONDecodeError:
                        pass

    # ─── Convenience Schema Builders ───
    # These class methods help you build common schema patterns
    # without writing raw JSON Schema by hand.

    @classmethod
    def for_checklist(cls, items_description: str = "checklist items", **kwargs):
        """
        Create a StructuredAgent that returns a checklist.

        Output format:
            {
                "items": [
                    {"task": "...", "status": "done|pending|failed", "notes": "..."}
                ],
                "summary": "..."
            }
        """
        schema = {
            "type": "object",
            "properties": {
                "items": {
                    "type": "array",
                    "description": items_description,
                    "items": {
                        "type": "object",
                        "properties": {
                            "task": {"type": "string"},
                            "status": {
                                "type": "string",
                                "enum": ["done", "pending", "failed"]
                            },
                            "notes": {"type": "string"},
                        },
                        "required": ["task", "status"],
                    },
                },
                "summary": {"type": "string"},
            },
            "required": ["items", "summary"],
        }
        return cls(schema=schema, schema_name="checklist", **kwargs)

    @classmethod
    def for_analysis(cls, **kwargs):
        """
        Create a StructuredAgent that returns an analysis report.

        Output format:
            {
                "findings": ["..."],
                "recommendations": ["..."],
                "risk_level": "low|medium|high",
                "summary": "..."
            }
        """
        schema = {
            "type": "object",
            "properties": {
                "findings": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "recommendations": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "risk_level": {
                    "type": "string",
                    "enum": ["low", "medium", "high"],
                },
                "summary": {"type": "string"},
            },
            "required": ["findings", "recommendations", "risk_level", "summary"],
        }
        return cls(schema=schema, schema_name="analysis", **kwargs)
