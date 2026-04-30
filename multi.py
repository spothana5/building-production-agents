"""
Layer 10: Multi-Agent Orchestration
====================================

WHAT THIS DOES:
  Lets you run multiple agents that work together on a task. Each agent
  has a specialized role, and an orchestrator coordinates their work.

WHY MULTI-AGENT:
  Single agents work great for focused tasks. But complex tasks benefit
  from specialization:
    - A "researcher" agent reads and analyzes code
    - A "planner" agent creates an implementation plan
    - A "coder" agent writes the code
    - A "reviewer" agent checks the result

  Each agent can have different models (haiku for fast tasks, opus for
  complex reasoning), different tools, and different system prompts.

HOW THE SDK SUPPORTS THIS:
  The SDK has an `agents` parameter in ClaudeAgentOptions that defines
  sub-agents. The parent agent can delegate to sub-agents during execution.
  But that's all inside a single run() call.

  Our approach is DIFFERENT and more explicit:
  - Each agent is an independent Agent instance
  - We run them sequentially or in parallel
  - Results pass between agents via MemoryStore
  - You have full control over the orchestration logic

DESIGN DECISIONS:
  Sequential vs Parallel:
    - Sequential: agents run one after another, each seeing previous results
    - Parallel: independent agents run concurrently, results merged

  We support both patterns:
    AgentTeam.run_sequential([...]) — like a pipeline
    AgentTeam.run_parallel([...])   — like a scatter-gather

  Message passing:
    Agents communicate through MemoryStore. Each agent's output gets
    saved to memory, and the next agent's system prompt includes
    that memory context. This is simple and debuggable.

  vs SDK's built-in sub-agents:
    The SDK's `agents` parameter creates sub-agents that the LLM can
    invoke during a run. Our MultiAgent gives YOU (the developer)
    explicit control over which agents run when. Both approaches
    are valid — choose based on who should decide (LLM vs developer).
"""

import asyncio
from dataclasses import dataclass, field
from typing import Any, Optional

from agent import Agent
from memory import MemoryStore


@dataclass
class AgentRole:
    """
    Defines a specialized agent role within a team.

    Each role specifies the agent's configuration and how its results
    should be saved to memory for other agents to use.

    Example:
        researcher = AgentRole(
            name="researcher",
            model="sonnet",
            tools=["Read", "Glob", "Grep"],
            system_prompt="You analyze codebases. Be thorough and precise.",
            result_key="research_findings",
        )
    """
    name: str
    """Unique role name (used as agent title and memory key prefix)."""

    prompt: str = ""
    """The prompt this agent will execute."""

    model: str = "sonnet"
    """Model to use for this role."""

    tools: list[str] = field(default_factory=list)
    """Tools available to this role."""

    system_prompt: Optional[str] = None
    """Role-specific system prompt."""

    permission_mode: str = "default"
    """Permission mode for this role."""

    result_key: Optional[str] = None
    """Memory key where this agent's result summary is stored.
    If None, defaults to '{name}_result'."""

    effort: Optional[str] = None
    max_budget_usd: Optional[float] = None
    max_turns: int = 100


@dataclass
class MultiAgent:
    """
    Runs a single agent with a specific role, sharing memory with a team.

    This is the building block. AgentTeam composes multiple MultiAgents.

    Example:
        memory = MemoryStore()
        agent = MultiAgent(
            role=AgentRole(name="analyzer", ...),
            memory=memory,
        )
        await agent.execute("Analyze this codebase")
    """

    role: AgentRole
    """The agent's role definition."""

    memory: MemoryStore = field(default_factory=MemoryStore)
    """Shared memory store for inter-agent communication."""

    cwd: Optional[str] = None
    """Working directory (shared across all agents in a team)."""

    # Result tracking
    completed: bool = field(default=False, init=False)
    cost_usd: float = field(default=0.0, init=False)

    async def execute(self, prompt: Optional[str] = None) -> bool:
        """
        Run this agent's role.

        1. Injects shared memory into system prompt (agent sees what
           previous agents discovered)
        2. Runs the agent with the role's config
        3. Saves a completion marker to memory

        Args:
            prompt: Override prompt (if None, uses role.prompt)

        Returns:
            True if completed successfully
        """
        prompt = prompt or self.role.prompt
        if not prompt:
            raise ValueError(f"No prompt for role '{self.role.name}'")

        # Build system prompt with shared memory context
        memory_context = self.memory.to_context_string()
        sys_prompt = self.role.system_prompt or ""
        if memory_context:
            sys_prompt = f"{sys_prompt}\n\n## Shared Context:\n{memory_context}"

        # Create and run agent
        agent = Agent(
            model=self.role.model,
            allowed_tools=self.role.tools,
            system_prompt=sys_prompt.strip() or None,
            permission_mode=self.role.permission_mode,
            max_turns=self.role.max_turns,
            cwd=self.cwd,
            title=self.role.name.upper(),
            effort=self.role.effort,
            max_budget_usd=self.role.max_budget_usd,
        )

        try:
            await agent.run(prompt)
            self.completed = True

            if agent.result_message:
                self.cost_usd = agent.result_message.total_cost_usd

            # Save completion to memory
            result_key = self.role.result_key or f"{self.role.name}_result"
            self.memory.set(
                key=result_key,
                value=f"Agent '{self.role.name}' completed successfully",
                category="agent_results",
            )

            return True

        except Exception as e:
            result_key = self.role.result_key or f"{self.role.name}_result"
            self.memory.set(
                key=result_key,
                value=f"Agent '{self.role.name}' failed: {e}",
                category="agent_results",
            )
            return False


@dataclass
class AgentTeam:
    """
    Orchestrates multiple agents working together.

    Provides two execution patterns:
    - Sequential: agents run one after another (pipeline)
    - Parallel: independent agents run concurrently (scatter-gather)

    All agents share a MemoryStore for communication.

    Example — Sequential pipeline:
        team = AgentTeam(cwd="/path/to/project")

        team.add_role(AgentRole(
            name="researcher",
            model="sonnet",
            tools=["Read", "Glob", "Grep"],
            system_prompt="You analyze codebases thoroughly.",
            prompt="List all Python files and summarize their purpose",
        ))

        team.add_role(AgentRole(
            name="reporter",
            model="haiku",
            tools=[],
            system_prompt="You write clear technical reports.",
            prompt="Based on the research findings, write a summary report",
        ))

        results = await team.run_sequential()
        print(f"Total cost: ${team.total_cost:.4f}")

    Example — Parallel execution:
        team = AgentTeam()

        team.add_role(AgentRole(
            name="security-checker",
            prompt="Check for security vulnerabilities",
            tools=["Read", "Grep"],
        ))

        team.add_role(AgentRole(
            name="perf-checker",
            prompt="Check for performance issues",
            tools=["Read", "Grep"],
        ))

        # Both run concurrently
        results = await team.run_parallel()
    """

    cwd: Optional[str] = None
    """Working directory shared by all agents."""

    memory: MemoryStore = field(default_factory=MemoryStore)
    """Shared memory for inter-agent communication."""

    roles: list[AgentRole] = field(default_factory=list)
    """Registered agent roles."""

    # Results
    _agents: list[MultiAgent] = field(default_factory=list, init=False)

    def add_role(self, role: AgentRole) -> None:
        """Add an agent role to the team."""
        self.roles.append(role)

    async def run_sequential(self) -> list[bool]:
        """
        Run all agents in sequence.

        Each agent sees the results of all previous agents via shared memory.
        If an agent fails, subsequent agents still run (they'll see the
        failure in memory).

        Returns:
            List of success booleans, one per role.
        """
        self._agents = []
        results = []

        for i, role in enumerate(self.roles):
            print(f"\n{'=' * 60}")
            print(f"  TEAM: Running agent {i + 1}/{len(self.roles)}: {role.name}")
            print(f"{'=' * 60}")

            agent = MultiAgent(
                role=role,
                memory=self.memory,
                cwd=self.cwd,
            )
            success = await agent.execute()
            self._agents.append(agent)
            results.append(success)

        self._print_summary()
        return results

    async def run_parallel(self) -> list[bool]:
        """
        Run all agents concurrently.

        Agents start at the same time with the same initial memory state.
        Results are written to memory as each agent completes.

        CAVEAT: Memory writes from concurrent agents may interleave.
        For tasks where order matters, use run_sequential().

        Returns:
            List of success booleans, one per role.
        """
        self._agents = []

        # Create all agents
        agents = [
            MultiAgent(role=role, memory=self.memory, cwd=self.cwd)
            for role in self.roles
        ]

        print(f"\n{'=' * 60}")
        print(f"  TEAM: Running {len(agents)} agents in parallel")
        print(f"{'=' * 60}")

        # Run concurrently
        tasks = [agent.execute() for agent in agents]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        self._agents = agents

        # Convert exceptions to False
        bool_results = []
        for r in results:
            if isinstance(r, Exception):
                bool_results.append(False)
            else:
                bool_results.append(bool(r))

        self._print_summary()
        return bool_results

    def _print_summary(self) -> None:
        """Print a summary of the team's execution."""
        print(f"\n{'=' * 60}")
        print("  TEAM SUMMARY")
        print(f"{'=' * 60}")
        for agent in self._agents:
            status = "OK" if agent.completed else "FAILED"
            print(f"  {agent.role.name}: {status} (${agent.cost_usd:.4f})")
        print(f"  Total cost: ${self.total_cost:.4f}")
        print(f"{'=' * 60}")

    @property
    def total_cost(self) -> float:
        """Total cost across all agents."""
        return sum(a.cost_usd for a in self._agents)

    @property
    def all_completed(self) -> bool:
        """Whether all agents completed successfully."""
        return all(a.completed for a in self._agents)
