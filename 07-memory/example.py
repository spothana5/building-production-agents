#!/usr/bin/env python3
"""
Example 05: Memory Store
=========================
Layer 5: Context management and history

Demonstrates short-term (in-memory) and long-term (file-based) memory.
Memory lets agents carry context between sessions.

Usage:
    python examples/05_memory.py
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent import MemoryStore


def main():
    # ── In-memory store (session-only) ──
    store = MemoryStore()  # No path = session-only

    # Save memories with categories
    store.set("user_name", "Alice", category="user")
    store.set("user_role", "senior engineer", category="user")
    store.set("project_name", "agent-basics", category="project")
    store.set("last_task", "code review of auth module", category="task")
    store.set("findings", ["SQL injection in login", "missing rate limit"], category="task")

    # Retrieve individual memories
    print("Individual retrieval:")
    print(f"  User: {store.get('user_name')}")
    print(f"  Role: {store.get('user_role')}")
    print(f"  Missing key: {store.get('nonexistent', 'default_value')}")

    # Get by category
    print(f"\nUser memories: {store.get_by_category('user')}")
    print(f"Task memories: {store.get_by_category('task')}")

    # Format as context for system prompt
    print("\nFormatted context (goes into system prompt):")
    print(store.to_context_string())

    # Filter by category
    print("Only user context:")
    print(store.to_context_string(categories=["user"]))

    # ── Persistent store (file-based) ──
    print("\n--- Persistent store ---")
    persistent = MemoryStore("/tmp/agent_memory_demo.json")

    persistent.set("session_count", 1, category="meta")
    persistent.set("last_prompt", "analyze codebase", category="history")
    persistent.save()
    print("Saved to /tmp/agent_memory_demo.json")

    # Simulate loading in a new session
    new_session = MemoryStore("/tmp/agent_memory_demo.json")
    new_session.load()
    print(f"Loaded session_count: {new_session.get('session_count')}")
    print(f"Loaded last_prompt: {new_session.get('last_prompt')}")

    # Clean up
    import os
    os.unlink("/tmp/agent_memory_demo.json")


if __name__ == "__main__":
    main()
