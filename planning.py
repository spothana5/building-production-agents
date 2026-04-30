"""
Layer 3: Planning Agent — Task Decomposition
=============================================

WHAT THIS DOES:
  Adds "planning" capability to the base Agent. The agent can break a
  complex goal into steps, then execute them one by one.

HOW PLANNING WORKS IN AN LLM AGENT:
  There's no magic "planning module" — planning is just a system prompt
  pattern. We tell Claude to:
    1. First, analyze the task and create a numbered plan
    2. Then execute each step, reporting progress
    3. Finally, summarize what was accomplished

  The SDK's agent loop handles the multi-turn execution automatically.
  Claude calls tools, gets results, reasons about them, calls more tools,
  etc. We just need to INSTRUCT it to plan first.

DESIGN DECISION — Prompt-based vs Code-based planning:
  Option A (what we do): Inject planning instructions into the system prompt.
    + Simple, flexible, no extra code
    + Claude's planning improves as the model improves
    - Less deterministic, harder to enforce exact plan format

  Option B: Parse Claude's plan output, then run each step as a separate
    query with its own agent instance.
    + More control, can parallelize steps
    + Can retry individual steps
    - Much more complex, fragile parsing
    - Overkill for most use cases

  We chose Option A. Option B is what Layer 10 (multi-agent) builds toward.

CONNECTS TO NEXT STEP:
  Planning tells the agent WHAT to do. Layer 4 (tools) gives it the
  ability to actually DO things — read files, run commands, etc.
"""

from dataclasses import dataclass, field
from typing import Optional

from agent import Agent


# ─── Planning prompt templates ───
# These are the system prompt fragments that turn a regular agent
# into a planning agent. You can customize these for your use case.

DEFAULT_PLANNING_PROMPT = """
You are a methodical agent that plans before acting.

When given a task:
1. PLAN: Break the task into numbered steps (3-7 steps max)
2. EXECUTE: Work through each step, reporting which step you're on
3. VERIFY: After all steps, verify the result meets the goal
4. SUMMARIZE: Give a concise summary of what was accomplished

Format your plan as:
## Plan
1. [Step description]
2. [Step description]
...

Then execute each step, prefixing with "## Step N: [description]"
"""

DETAILED_PLANNING_PROMPT = """
You are a senior engineer who plans carefully before writing any code.

When given a task:
1. ANALYZE: Understand what's being asked. Identify unknowns.
2. RESEARCH: Read relevant files, check existing patterns.
3. PLAN: Create a numbered implementation plan with:
   - What files to modify/create
   - What changes to make in each file
   - What order to make changes (dependencies first)
   - How to verify each change works
4. EXECUTE: Implement the plan step by step.
5. VERIFY: Run tests or checks to confirm everything works.
6. SUMMARIZE: Report what was done and any issues found.

Always explain your reasoning before acting.
"""


@dataclass
class PlanningAgent(Agent):
    """
    An agent that plans before acting.

    Extends the base Agent by injecting planning instructions into the
    system prompt. The SDK's built-in agent loop handles the actual
    multi-turn execution — we just shape Claude's behavior via prompt.

    INHERITANCE PATTERN:
    PlanningAgent IS-A Agent. It overrides _build_options() to inject
    the planning prompt, but everything else (streaming, cleanup, etc.)
    is inherited from Agent.

    Example:
        agent = PlanningAgent(
            model="sonnet",
            allowed_tools=["Read", "Write", "Bash"],
            task_description="Refactor the auth module",
            planning_mode="detailed",
        )
        await agent.run("Refactor the auth module to use JWT tokens")
    """

    planning_mode: str = "default"
    """Planning depth: "default" for standard planning, "detailed" for
    engineering-focused planning with research and verification."""

    task_description: Optional[str] = None
    """Optional high-level task description. If set, it's included in the
    system prompt to give Claude more context about the overall goal."""

    def _get_planning_prompt(self) -> str:
        """
        Build the planning system prompt based on mode.

        Returns the planning instructions that will be appended to the
        base system prompt (if any) before being sent to the SDK.
        """
        if self.planning_mode == "detailed":
            base = DETAILED_PLANNING_PROMPT
        else:
            base = DEFAULT_PLANNING_PROMPT

        if self.task_description:
            base += f"\n\nOverall task context: {self.task_description}\n"

        return base

    def _build_options(self):
        """
        Override to inject planning instructions into system prompt.

        HOW THIS WORKS:
        1. Get the planning prompt text
        2. Combine it with any user-provided system_prompt
        3. Let the parent class handle the rest (model resolution, etc.)

        The trick is: we temporarily modify self.system_prompt before
        calling super()._build_options(), then restore it. This way
        the parent's option-building logic handles everything correctly.
        """
        # Combine planning prompt with user's system prompt
        planning_text = self._get_planning_prompt()

        original_prompt = self.system_prompt
        if self.system_prompt:
            self.system_prompt = f"{planning_text}\n\n{self.system_prompt}"
        else:
            self.system_prompt = planning_text

        # Let parent build the full options dict
        options = super()._build_options()

        # Restore original (in case run() is called multiple times)
        self.system_prompt = original_prompt

        return options
