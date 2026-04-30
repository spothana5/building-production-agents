"""
Layer 5: Memory — Context Management & History
===============================================

WHAT THIS DOES:
  Gives the agent memory — the ability to remember what happened earlier
  in the session (short-term) and across sessions (long-term).

HOW MEMORY WORKS IN LLM AGENTS:
  LLMs are stateless. Each API call sees only what you put in the prompt.
  "Memory" is just carefully managing what goes into the context window.

  Two types:
  ┌───────────────┬──────────────────────────────────────────────────┐
  │ SHORT-TERM    │ What happened in this session. Implemented by    │
  │ (working)     │ appending conversation history to the prompt.    │
  │               │ The SDK handles this automatically within a      │
  │               │ single run() — Claude sees all previous turns.   │
  ├───────────────┼──────────────────────────────────────────────────┤
  │ LONG-TERM     │ What happened in previous sessions. Implemented  │
  │ (persistent)  │ by saving key facts to files and loading them    │
  │               │ into the system prompt of future sessions.       │
  └───────────────┴──────────────────────────────────────────────────┘

  The SDK handles short-term memory within a single run() automatically.
  This layer adds:
  1. A MemoryStore for saving/loading facts across sessions
  2. Integration with the Agent's system prompt to inject memories

DESIGN DECISION — File-based vs Database:
  We use simple JSON files. Why?
  - Zero dependencies (no Redis, no SQLite setup)
  - Human-readable and debuggable
  - Good enough for single-user agent sessions
  - Easy to back up, version control, or inspect

  For production multi-user systems, you'd swap the storage backend
  to SQLite, Redis, or a vector DB (for semantic search).

CONNECTS TO NEXT STEP:
  Memory lets the agent remember. Layer 6 (iteration loop) uses memory
  to track progress across multiple reasoning cycles.
"""

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


@dataclass
class MemoryEntry:
    """
    A single memory record.

    Each memory has:
    - key: unique identifier (e.g. "user_preference_timezone")
    - value: the actual data (any JSON-serializable value)
    - category: grouping tag (e.g. "user", "task", "context")
    - timestamp: when it was created/updated
    - metadata: optional extra info (source, confidence, etc.)
    """
    key: str
    value: Any
    category: str = "general"
    timestamp: float = field(default_factory=time.time)
    metadata: dict[str, Any] = field(default_factory=dict)


class MemoryStore:
    """
    Persistent key-value memory store for agent sessions.

    USAGE PATTERN:
    1. Create a store with a file path
    2. Load existing memories (if any)
    3. Get/set memories during agent execution
    4. Save memories for future sessions

    Example:
        store = MemoryStore("/path/to/memories.json")
        store.load()

        # Save a memory
        store.set("user_name", "Alice", category="user")

        # Retrieve it
        name = store.get("user_name")  # → "Alice"

        # Get all memories as context for system prompt
        context = store.to_context_string()

        # Persist to disk
        store.save()

    HOW THIS INTEGRATES WITH THE AGENT:
    Before calling agent.run(), inject memories into the system prompt:

        memories = store.to_context_string()
        agent = Agent(
            system_prompt=f"Previous context:\\n{memories}\\n\\nYour task: ..."
        )
    """

    def __init__(self, path: Optional[str] = None):
        """
        Args:
            path: File path for persistent storage. If None, memory is
                  session-only (in-memory, lost when process exits).
        """
        self._path = Path(path) if path else None
        self._entries: dict[str, MemoryEntry] = {}

    def set(
        self,
        key: str,
        value: Any,
        category: str = "general",
        metadata: Optional[dict[str, Any]] = None,
    ) -> None:
        """
        Store a memory. Overwrites if key already exists.

        Args:
            key: Unique identifier
            value: Data to remember (must be JSON-serializable)
            category: Grouping tag for filtering
            metadata: Optional extra info
        """
        self._entries[key] = MemoryEntry(
            key=key,
            value=value,
            category=category,
            timestamp=time.time(),
            metadata=metadata or {},
        )

    def get(self, key: str, default: Any = None) -> Any:
        """Get a memory value by key. Returns default if not found."""
        entry = self._entries.get(key)
        return entry.value if entry else default

    def get_entry(self, key: str) -> Optional[MemoryEntry]:
        """Get the full MemoryEntry (with metadata, timestamp, etc.)."""
        return self._entries.get(key)

    def delete(self, key: str) -> bool:
        """Delete a memory. Returns True if it existed."""
        return self._entries.pop(key, None) is not None

    def list_keys(self, category: Optional[str] = None) -> list[str]:
        """List all keys, optionally filtered by category."""
        if category:
            return [k for k, v in self._entries.items() if v.category == category]
        return list(self._entries.keys())

    def get_by_category(self, category: str) -> dict[str, Any]:
        """Get all memories in a category as a {key: value} dict."""
        return {
            k: v.value
            for k, v in self._entries.items()
            if v.category == category
        }

    def to_context_string(self, categories: Optional[list[str]] = None) -> str:
        """
        Format all memories as a string suitable for system prompt injection.

        This is the KEY INTEGRATION POINT. The output of this method goes
        into the agent's system prompt so Claude can "remember" things.

        Args:
            categories: If provided, only include memories from these categories.

        Returns:
            Formatted string like:
              ## Memory: user
              - user_name: Alice
              - user_timezone: PST

              ## Memory: task
              - last_completed_step: 3
              - total_steps: 7
        """
        if not self._entries:
            return ""

        # Group by category
        grouped: dict[str, list[tuple[str, Any]]] = {}
        for key, entry in self._entries.items():
            if categories and entry.category not in categories:
                continue
            cat = entry.category
            if cat not in grouped:
                grouped[cat] = []
            grouped[cat].append((key, entry.value))

        # Format as readable text
        parts = []
        for category, items in sorted(grouped.items()):
            parts.append(f"## Memory: {category}")
            for key, value in items:
                # Format value: if it's a complex object, use compact JSON
                if isinstance(value, (dict, list)):
                    val_str = json.dumps(value, indent=None)
                else:
                    val_str = str(value)
                parts.append(f"- {key}: {val_str}")
            parts.append("")  # blank line between categories

        return "\n".join(parts)

    def save(self) -> None:
        """
        Persist memories to disk as JSON.

        File format:
        {
            "key1": {"value": ..., "category": "...", "timestamp": ..., "metadata": {...}},
            "key2": ...
        }
        """
        if not self._path:
            return  # No path = session-only memory

        data = {}
        for key, entry in self._entries.items():
            data[key] = {
                "value": entry.value,
                "category": entry.category,
                "timestamp": entry.timestamp,
                "metadata": entry.metadata,
            }

        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def load(self) -> None:
        """
        Load memories from disk. Merges with any in-memory entries
        (in-memory entries take precedence on key conflicts).
        """
        if not self._path or not self._path.exists():
            return

        data = json.loads(self._path.read_text(encoding="utf-8"))
        for key, record in data.items():
            if key not in self._entries:  # Don't overwrite in-memory entries
                self._entries[key] = MemoryEntry(
                    key=key,
                    value=record["value"],
                    category=record.get("category", "general"),
                    timestamp=record.get("timestamp", 0),
                    metadata=record.get("metadata", {}),
                )

    def clear(self, category: Optional[str] = None) -> int:
        """
        Clear memories. Returns count of entries removed.

        Args:
            category: If set, only clear this category. None = clear all.
        """
        if category is None:
            count = len(self._entries)
            self._entries.clear()
            return count

        to_remove = [k for k, v in self._entries.items() if v.category == category]
        for k in to_remove:
            del self._entries[k]
        return len(to_remove)

    def __len__(self) -> int:
        return len(self._entries)

    def __contains__(self, key: str) -> bool:
        return key in self._entries
