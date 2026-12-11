from __future__ import annotations

from chatup.agents.runtime import AppRuntime


def list_all_memory(runtime: AppRuntime, user_id: str) -> dict[str, list[dict]]:
    """Return all of a user's long-term memories grouped by type.

    Keys match ``MemoryListResponse`` (semantic, episodic, profile, procedural);
    each value is a list of the stored memory contents.
    """
    grouped = runtime.list_memories(user_id)
    return {
        "semantic": [item.dict() for item in grouped["semantic"]],
        "episodic": [item.dict() for item in grouped["episodic"]],
        "profile": [item.dict() for item in grouped["user_profile"]],
        "procedural": [item.dict() for item in grouped["procedural"]],
    }


def list_memory_by_user(
    runtime: AppRuntime, user_id: str, memory_type: str
) -> list[dict]:
    """Return a single memory type for a user (empty list if unknown type)."""
    return runtime.list_memories_by_type(user_id, memory_type)
