"""
Timeout Protection — Prevents the Agent from Hanging Forever
=============================================================

WHAT THIS DOES:
  Adds three independent timeouts to the streaming loop so the agent
  never gets stuck waiting indefinitely:

  ┌──────────────────┬──────────┬──────────────────────────────────────┐
  │ Timeout          │ Default  │ What it catches                      │
  ├──────────────────┼──────────┼──────────────────────────────────────┤
  │ STREAM timeout   │ 1800s    │ API outage, network drop, stalled    │
  │                  │ (30 min) │ connection — no messages at all       │
  ├──────────────────┼──────────┼──────────────────────────────────────┤
  │ TOOL CALL timeout│ 600s     │ Stuck tool, infinite loop, JSON      │
  │                  │ (10 min) │ escaping bug in tool parameters       │
  ├──────────────────┼──────────┼──────────────────────────────────────┤
  │ INIT timeout     │ 120s     │ Bedrock cold start, DNS failure,     │
  │                  │ (2 min)  │ backend not responding                │
  └──────────────────┴──────────┴──────────────────────────────────────┘

WHY THIS IS CRITICAL:
  Without timeouts, a stalled API connection or stuck tool call causes
  the agent to hang FOREVER. No error, no recovery, just silence.
  This is the #1 production issue with naive agent implementations.

THE CONCURRENT TASK PATTERN (how the timeout-protected loop works):

  Instead of a simple sequential loop that can hang:

    # DANGEROUS — hangs forever if stream stalls
    async for msg in receive_messages():
        handle(msg)

  We run TWO concurrent async tasks that RACE against each other:

    ┌──────────────────┐      ┌──────────────────┐
    │  receive_task     │      │  monitor_task     │
    │                   │      │                   │
    │  Reads messages   │      │  Sleeps 60s       │
    │  from the SDK.    │      │  Wakes up.        │
    │  On each message: │      │  Checks: is       │
    │  updates the      │─────→│  last_message_time│
    │  "last_message    │shared│  stale?           │
    │  _time" timestamp │ var  │  If yes → raise   │
    │                   │      │  TimeoutError     │
    └────────┬─────────┘      └────────┬──────────┘
             │                          │
             └──── asyncio.wait() ──────┘
                   return_when=FIRST_COMPLETED

  If receive_task finishes first → normal completion, cancel monitor.
  If monitor_task fires first  → TimeoutError raised, cancel receive.

  The shared mutable variable `last_message_time` is the bridge:
  receive_task WRITES it on every message, monitor_task READS it
  periodically. This is safe because both run in the same event loop
  thread (no threading, no race conditions).

DESIGN DECISIONS:
  - Three INDEPENDENT timeouts (not one global) because each failure
    mode needs a different threshold. A 10-minute tool call is fine
    but 10 minutes of silence from the API is not.
  - We use asyncio.wait() with FIRST_COMPLETED, NOT asyncio.gather(),
    because gather() waits for ALL tasks. We need to stop as soon as
    EITHER task finishes.
  - The monitor task runs in an infinite loop with asyncio.sleep().
    It only exits via cancellation or by raising TimeoutError.
  - Init timeout uses an environment variable
    (CLAUDE_CODE_STREAM_CLOSE_TIMEOUT) because the SDK reads it
    internally during connect().

HOW THIS CONNECTS TO agent.py:
  TimeoutAgent inherits from Agent (Layer 2). It overrides run() to
  replace the simple streaming loop with the concurrent task pattern.
  All message handlers (_handle_stream_event, etc.) are inherited
  unchanged — we only change HOW we receive messages, not how we
  process them.
"""

import asyncio
import os
import time
from dataclasses import dataclass, field
from typing import Any, Optional

# ─── SDK Imports ───
# Same ones Agent uses — we need them for the streaming loop
from claude_agent_sdk import ClaudeSDKClient
from claude_agent_sdk.types import (
    ClaudeAgentOptions,
    StreamEvent,        # Real-time partial updates (text deltas, tool chunks)
    AssistantMessage,   # Complete assistant turn
    SystemMessage,      # Tool results
    ResultMessage,      # Final metrics
)

# ─── Our imports ───
# We inherit from Agent and use StreamState for shared loop state.
# resolve_model translates aliases like "sonnet" → "claude-sonnet-4-6"
import Agent, StreamState
import resolve_model


# ─── TimeoutConfig: all timeout values in one place ───
# We group these in a separate dataclass so you can pass a single
# config object rather than 4 individual parameters.

@dataclass
class TimeoutConfig:
    """
    Timeout configuration for the agent streaming loop.

    All values are in seconds. Override individual values as needed:

        config = TimeoutConfig(stream_timeout=300)  # 5 min instead of 30

    WHY A SEPARATE DATACLASS:
    Grouping timeout values keeps the Agent's field list clean.
    You pass one object instead of 4 parameters. And you can create
    preset configs for different environments:

        FAST = TimeoutConfig(stream_timeout=60, tool_call_timeout=30)
        PATIENT = TimeoutConfig(stream_timeout=3600, tool_call_timeout=1200)
    """

    init_timeout: int = 120
    """Max seconds for SDK initialization/connect.
    Sets the CLAUDE_CODE_STREAM_CLOSE_TIMEOUT env var internally.
    Increase this for slow backends (e.g., Bedrock cold starts can
    take 30-60s to spin up a new inference endpoint)."""

    stream_timeout: int = 1800
    """Max seconds without ANY message from the API.
    If this fires, the connection is almost certainly dead.
    30 minutes is generous — most responses come within seconds.
    Lower this to 300-600 for interactive use cases."""

    tool_call_timeout: int = 600
    """Max seconds for a SINGLE tool call to complete.
    If a tool runs longer than this, it's probably stuck.
    Common cause: JSON escaping issues create malformed tool input
    that the SDK keeps trying to parse forever."""

    heartbeat_interval: int = 60
    """How often (seconds) the monitor task wakes up to check timeouts.
    Lower = faster detection but slightly more CPU usage.
    60 seconds means worst case you detect a timeout ~60s late.
    For interactive apps, consider lowering to 10-15 seconds."""


# ─── TimeoutAgent: the main class ───

@dataclass
class TimeoutAgent(Agent):
    """
    Agent with production-grade timeout protection.

    Extends Agent by replacing the simple streaming loop with a concurrent
    receive + monitor pattern using asyncio.wait(FIRST_COMPLETED).

    Example — Basic usage:
        agent = TimeoutAgent(
            model="sonnet",
            allowed_tools=["Read", "Bash"],
        )
        try:
            await agent.run("Analyze this codebase")
        except TimeoutError as e:
            print(f"Agent timed out: {e}")

    Example — Custom timeouts:
        agent = TimeoutAgent(
            model="sonnet",
            allowed_tools=["Read", "Bash"],
            timeout=TimeoutConfig(
                stream_timeout=600,       # 10 min max silence
                tool_call_timeout=120,    # 2 min max per tool
                heartbeat_interval=30,    # Check every 30s
            ),
        )

    HOW IT DIFFERS FROM base Agent:
    Agent.run() uses a simple `async for` loop — no timeout, hangs forever.
    TimeoutAgent.run() wraps that loop in asyncio.wait() with a concurrent
    monitor task that raises TimeoutError if thresholds are exceeded.
    """

    timeout: TimeoutConfig = field(default_factory=TimeoutConfig)
    """Timeout configuration. Override individual values or pass a
    TimeoutConfig instance. Default: 30min stream, 10min tool, 2min init."""

    # ─────────────────────────────────────────────
    # INIT TIMEOUT
    # ─────────────────────────────────────────────
    # The SDK reads this env var during connect() to know how long
    # to wait for the initial handshake.

    def _set_init_timeout(self) -> None:
        """
        Set the SDK initialization timeout via environment variable.

        KEY CONCEPT:
        The SDK checks os.environ["CLAUDE_CODE_STREAM_CLOSE_TIMEOUT"]
        during client.connect(). If the backend doesn't respond within
        this time, connect() raises an error. We convert our seconds
        config to milliseconds (what the env var expects).
        """
        timeout_ms = str(int(self.timeout.init_timeout * 1000))
        os.environ["CLAUDE_CODE_STREAM_CLOSE_TIMEOUT"] = timeout_ms  # ← SDK reads this

    # ─────────────────────────────────────────────
    # THE TIMEOUT-PROTECTED STREAMING LOOP
    # ─────────────────────────────────────────────
    # This replaces Agent.run()'s simple sequential loop with the
    # concurrent receive_task + monitor_task pattern.

    async def run(self, prompt: str) -> None:
        """
        Run agent with timeout-protected streaming loop.

        LIFECYCLE (same as Agent, but wrapped with timeout monitoring):
          1. build_options → create client → set init timeout → connect
          2. Send prompt via query()
          3. Launch TWO concurrent tasks:
             - receive_with_timeout: reads messages, updates heartbeat
             - timeout_monitor: checks heartbeat periodically
          4. asyncio.wait(FIRST_COMPLETED) — whichever finishes first wins
          5. Cancel the loser, propagate any exceptions
          6. Cleanup in finally block (always runs)

        Raises:
            TimeoutError: If stream or tool call exceeds configured limits
        """
        # ── Step 1: Initialize (same as Agent, plus init timeout) ──
        options = self._build_options()
        self._client = ClaudeSDKClient(options)
        self._set_init_timeout()                # ← Set env var BEFORE connect()
        await self._client.connect()            # ← SDK checks timeout env var here

        # ── Print header ──
        model_id = resolve_model(self.model)
        print("=" * 60)
        print(f"  {self.title}  |  model: {model_id}")
        print("=" * 60)
        print(f"\n  Prompt: {prompt}\n")
        print("-" * 60)

        state = StreamState()

        # ── Shared mutable timestamp ──
        # This is the BRIDGE between the two concurrent tasks.
        # receive_task WRITES this on every message it receives.
        # monitor_task READS this to check for staleness.
        # Safe because both run in the same event loop (no threading).
        last_message_time = time.time()

        try:
            # ── Step 2: Send prompt ──
            await self._client.query(prompt)    # ← Starts the agent loop in SDK backend

            if self._client._query:
                from claude_agent_sdk._internal.message_parser import parse_message

                # ─── TASK 1: Receive and process messages ───
                # This is the same loop as Agent.run(), but with two additions:
                #   a) Updates last_message_time on every message (heartbeat)
                #   b) Tracks tool call start times (for tool_call_timeout)
                async def receive_with_timeout():
                    nonlocal last_message_time   # ← Write to the shared variable

                    async for raw_msg in self._client._query.receive_messages():

                        # ── Update heartbeat ──
                        # Every message we receive resets the clock.
                        # The monitor checks this to detect silence.
                        last_message_time = time.time()

                        # ── Capture raw result data for metrics ──
                        if raw_msg.get("type") == "result":
                            state.raw_result_data = raw_msg

                        msg = parse_message(raw_msg)  # ← Dict → typed object

                        # ── Track tool call timing ──
                        # When a tool_use content block starts, we record the
                        # start time. When it stops, we clear it. The monitor
                        # checks if the elapsed time exceeds tool_call_timeout.
                        if isinstance(msg, StreamEvent):
                            event = msg.event
                            event_type = event.get("type")

                            if event_type == "content_block_start":
                                block = event.get("content_block", {})
                                if block.get("type") == "tool_use":
                                    state.current_tool_name = block.get("name", "unknown")
                                    state.current_tool_start_time = time.time()  # ← Start clock

                            elif event_type == "content_block_stop":
                                if state.current_tool_name:
                                    state.current_tool_name = None             # ← Clear tracking
                                    state.current_tool_start_time = None       # ← Stop clock

                        # ── Dispatch to handlers (inherited from Agent) ──
                        # These are the same handlers defined in agent.py.
                        # We don't override them — only HOW we receive changes.
                        if isinstance(msg, StreamEvent):
                            self._handle_stream_event(msg, state)
                        elif isinstance(msg, AssistantMessage):
                            self._handle_assistant_message(msg, state)
                        elif isinstance(msg, SystemMessage):
                            self._handle_system_message(msg)
                        elif isinstance(msg, ResultMessage):
                            self._handle_result_message(msg, state)
                            return  # ← Normal completion: stream finished

                # ─── TASK 2: Timeout monitor ───
                # Runs forever in a sleep-check loop. Wakes up every
                # heartbeat_interval seconds and checks two things:
                #   1. Has the stream been silent too long? (stream_timeout)
                #   2. Has a single tool call been running too long? (tool_call_timeout)
                # If either check fails, it raises TimeoutError, which
                # causes asyncio.wait() to complete and the receive_task
                # to get cancelled.
                async def timeout_monitor():
                    nonlocal last_message_time    # ← Read the shared variable

                    while True:
                        await asyncio.sleep(self.timeout.heartbeat_interval)  # ← Sleep between checks
                        now = time.time()

                        # ── Check #1: Stream timeout ──
                        # How long since we received ANY message?
                        # If this exceeds stream_timeout, the connection is dead.
                        stream_elapsed = now - last_message_time
                        if stream_elapsed > self.timeout.stream_timeout:
                            raise TimeoutError(
                                f"Stream timeout: No message for {stream_elapsed:.0f}s "
                                f"(limit: {self.timeout.stream_timeout}s)"
                            )

                        # ── Check #2: Tool call timeout ──
                        # Is a specific tool call taking too long?
                        # This catches stuck tools that keep the stream alive
                        # (partial JSON chunks flowing) but never finish.
                        if state.current_tool_name and state.current_tool_start_time:
                            tool_elapsed = now - state.current_tool_start_time
                            if tool_elapsed > self.timeout.tool_call_timeout:
                                raise TimeoutError(
                                    f"Tool timeout: '{state.current_tool_name}' running "
                                    f"{tool_elapsed:.0f}s (limit: {self.timeout.tool_call_timeout}s). "
                                    f"May indicate a JSON escaping issue in tool parameters."
                                )

                # ── Step 3: Run both tasks concurrently ──
                receive_task = asyncio.create_task(receive_with_timeout())
                monitor_task = asyncio.create_task(timeout_monitor())

                try:
                    # ── asyncio.wait() with FIRST_COMPLETED ──
                    # This is the KEY: we wait for EITHER task to finish.
                    # - receive finishes first → normal completion
                    # - monitor finishes first → timeout occurred (it raised)
                    # We get back two sets: done (finished) and pending (still running)
                    done, pending = await asyncio.wait(
                        [receive_task, monitor_task],
                        return_when=asyncio.FIRST_COMPLETED,
                    )

                    # ── Step 4: Cancel whichever didn't finish ──
                    # If receive finished, cancel monitor (no longer needed).
                    # If monitor finished (raised timeout), cancel receive.
                    for task in pending:
                        task.cancel()
                        try:
                            await task            # ← Wait for cancellation to complete
                        except asyncio.CancelledError:
                            pass                  # ← Expected — we just cancelled it

                    # ── Step 5: Re-raise any exceptions ──
                    # If the monitor raised TimeoutError, it surfaces here.
                    # If receive raised an unexpected error, it surfaces too.
                    for task in done:
                        exc = task.exception()
                        if exc:
                            raise exc             # ← Propagate TimeoutError or other

                except Exception:
                    # ── Emergency cleanup: cancel BOTH tasks ──
                    # If something unexpected happens, make sure neither
                    # task is left running (prevents leaked coroutines).
                    for task in [receive_task, monitor_task]:
                        task.cancel()
                        try:
                            await task
                        except (asyncio.CancelledError, Exception):
                            pass                  # ← Swallow during cleanup
                    raise                         # ← Re-raise the original exception

        finally:
            # ── Step 6: Cleanup (always runs, even on timeout) ──
            await self.cleanup()
