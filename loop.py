"""
Layer 6: Reasoning Loop — Multi-Step Agent Cycle
=================================================

WHAT THIS DOES:
  Wraps the base Agent in a higher-level loop that can run multiple
  agent sessions with context carried between them. This enables:
    - Breaking a big task into sub-tasks, each with its own agent run
    - Carrying results from one run into the next via memory
    - Retry logic if a step fails
    - Progress tracking across the full task

WHY WE NEED THIS:
  The base Agent.run() handles ONE prompt → response cycle (which may
  involve many turns of tool use internally). But some tasks need
  MULTIPLE cycles with different prompts, where each cycle builds on
  the results of the previous one.

  Example: "Analyze this codebase and write a report"
    Cycle 1: "List all Python files and their purpose"
    Cycle 2: "Based on [cycle 1 results], identify the main patterns"
    Cycle 3: "Based on [cycle 2 results], write the final report"

HOW IT WORKS:
  The ReasoningAgent takes a list of "steps" (prompts). For each step:
    1. Inject previous results into memory
    2. Build a prompt that includes the step + context
    3. Run the base Agent
    4. Capture the result
    5. Move to the next step

DESIGN DECISION — Multi-run vs Single-run:
  The SDK's agent loop already does multi-turn reasoning within a single
  run(). So when do you need multiple runs?

  Single run (Agent.run()): Best for "do this one thing" tasks.
    Claude handles all the back-and-forth internally.

  Multiple runs (ReasoningAgent.run_steps()): Best for:
    - Tasks where you want to control the progression
    - Tasks where intermediate results need human review
    - Tasks where you want different tool sets per step
    - Tasks that might fail and need retry at a specific step

CONNECTS TO NEXT STEP:
  The reasoning loop produces results. Layer 7 (structured output) ensures
  those results conform to a specific JSON schema.
"""

import asyncio
from dataclasses import dataclass, field
from typing import Any, Optional

from agent import Agent
from memory import MemoryStore


@dataclass
class StepResult:
    """
    Result of a single reasoning step.

    Captures what happened during one agent run so we can pass context
    to subsequent steps.
    """
    step_index: int
    prompt: str
    completed: bool = False
    error: Optional[str] = None
    cost_usd: float = 0.0
    turns: int = 0
    duration_ms: int = 0


@dataclass
class ReasoningAgent:
    """
    Multi-step reasoning agent with memory between steps.

    Runs a sequence of prompts through the base Agent, carrying context
    from each step to the next via MemoryStore.

    Example — Simple multi-step:
        agent = ReasoningAgent(
            model="sonnet",
            allowed_tools=["Read", "Bash", "Glob"],
        )

        results = await agent.run_steps([
            "List all Python files in the project",
            "Identify which files handle authentication",
            "Summarize the authentication flow",
        ])

    Example — With memory persistence:
        memory = MemoryStore("/tmp/agent_memory.json")
        memory.load()

        agent = ReasoningAgent(
            model="sonnet",
            allowed_tools=["Read"],
            memory=memory,
        )

        results = await agent.run_steps([
            "Read the README and summarize the project",
        ])

        memory.save()  # Persist for next session
    """

    # ── Agent configuration (passed through to base Agent) ──
    model: str = "sonnet"
    allowed_tools: list[str] = field(default_factory=list)
    system_prompt: Optional[str] = None
    permission_mode: str = "default"
    max_turns: int = 100
    cwd: Optional[str] = None
    title: str = "REASONING AGENT"
    thinking: Optional[dict] = None
    effort: Optional[str] = None
    max_budget_usd: Optional[float] = None

    # ── Reasoning-specific config ──
    memory: Optional[MemoryStore] = None
    """Memory store for carrying context between steps. If None, a
    session-only (in-memory) store is created automatically."""

    max_retries: int = 1
    """How many times to retry a failed step before giving up."""

    # ── Results ──
    step_results: list[StepResult] = field(default_factory=list, init=False)

    def __post_init__(self):
        """Initialize memory if not provided."""
        if self.memory is None:
            self.memory = MemoryStore()  # In-memory only

    async def run_steps(self, steps: list[str]) -> list[StepResult]:
        """
        Execute a sequence of prompts, carrying context between them.

        For each step:
        1. Build context from memory (previous step results)
        2. Create a base Agent with that context
        3. Run the agent
        4. Save results to memory
        5. Move to next step

        Args:
            steps: List of prompt strings, executed in order.

        Returns:
            List of StepResult objects, one per step.
        """
        self.step_results = []
        total_steps = len(steps)

        for i, step_prompt in enumerate(steps):
            print(f"\n{'#' * 60}")
            print(f"  STEP {i + 1} of {total_steps}")
            print(f"{'#' * 60}\n")

            result = await self._run_single_step(i, step_prompt, total_steps)
            self.step_results.append(result)

            # Store step result in memory for next step's context
            self.memory.set(
                key=f"step_{i}_completed",
                value=result.completed,
                category="progress",
            )

            if not result.completed:
                print(f"\n  Step {i + 1} failed: {result.error}")
                print("  Stopping reasoning loop.")
                break

        return self.step_results

    async def _run_single_step(
        self, index: int, prompt: str, total_steps: int
    ) -> StepResult:
        """
        Run a single step with retry logic.

        Builds context from memory, creates a fresh Agent, runs it,
        and captures the result.
        """
        result = StepResult(step_index=index, prompt=prompt)

        for attempt in range(self.max_retries + 1):
            try:
                # Build context-enriched prompt
                enriched_prompt = self._build_enriched_prompt(
                    prompt, index, total_steps
                )

                # Build system prompt with memory context
                memory_context = self.memory.to_context_string()
                sys_prompt = self.system_prompt or ""
                if memory_context:
                    sys_prompt = f"{sys_prompt}\n\n## Context from previous steps:\n{memory_context}"

                # Create a fresh Agent for this step
                agent = Agent(
                    model=self.model,
                    allowed_tools=self.allowed_tools,
                    system_prompt=sys_prompt.strip() or None,
                    permission_mode=self.permission_mode,
                    max_turns=self.max_turns,
                    cwd=self.cwd,
                    title=f"{self.title} | Step {index + 1}/{total_steps}",
                    thinking=self.thinking,
                    effort=self.effort,
                    max_budget_usd=self.max_budget_usd,
                )

                # Run the agent
                await agent.run(enriched_prompt)

                # Capture metrics
                if agent.result_message:
                    result.completed = True
                    result.cost_usd = agent.result_message.total_cost_usd
                    result.turns = agent.result_message.num_turns
                    result.duration_ms = agent.result_message.duration_ms

                return result

            except Exception as e:
                result.error = str(e)
                if attempt < self.max_retries:
                    print(f"\n  Step {index + 1} failed (attempt {attempt + 1}), retrying...")
                    await asyncio.sleep(1)  # Brief pause before retry

        return result

    def _build_enriched_prompt(
        self, prompt: str, step_index: int, total_steps: int
    ) -> str:
        """
        Enrich a step's prompt with progress context.

        Adds step number and reminder of overall progress.
        """
        parts = [
            f"[Step {step_index + 1} of {total_steps}]",
            prompt,
        ]
        return "\n".join(parts)

    @property
    def total_cost(self) -> float:
        """Total cost across all completed steps."""
        return sum(r.cost_usd for r in self.step_results)

    @property
    def all_completed(self) -> bool:
        """Whether all steps completed successfully."""
        return all(r.completed for r in self.step_results)
