"""Parse ChatGPT's conversations.json export into clean conversation objects."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Message:
    role: str
    text: str
    timestamp: float | None = None


@dataclass
class Conversation:
    id: str
    title: str
    create_time: float | None = None
    update_time: float | None = None
    messages: list[Message] = field(default_factory=list)

    def message_count(self) -> int:
        return len(self.messages)

    def total_text_length(self) -> int:
        return sum(len(m.text) for m in self.messages)

    def as_transcript(self) -> str:
        """Format as a readable transcript for the LLM to analyze."""
        lines = []
        for msg in self.messages:
            role_label = "USER" if msg.role == "user" else "ASSISTANT"
            lines.append(f"[{role_label}]: {msg.text}")
        return "\n\n".join(lines)


def _extract_message_chain(mapping: dict) -> list[Message]:
    """Walk the mapping tree to extract messages in order.

    The mapping is a tree (nodes with parent/children refs).
    We find the root, then follow the first child path to get
    the main conversation thread.
    """
    parent_ids = {node.get("parent") for node in mapping.values() if node.get("parent")}
    child_ids = set()
    for node in mapping.values():
        child_ids.update(node.get("children", []))

    roots = [nid for nid in mapping if nid not in child_ids]
    if not roots:
        return []

    messages = []
    current_id = roots[0]

    while current_id:
        node = mapping.get(current_id)
        if not node:
            break

        msg_data = node.get("message")
        if msg_data and msg_data.get("content"):
            role = msg_data.get("author", {}).get("role", "unknown")
            content = msg_data["content"]
            parts = content.get("parts", [])

            text_parts = [str(p) for p in parts if isinstance(p, str)]
            text = "\n".join(text_parts).strip()

            if text and role in ("user", "assistant"):
                messages.append(Message(
                    role=role,
                    text=text,
                    timestamp=msg_data.get("create_time"),
                ))

        children = node.get("children", [])
        current_id = children[0] if children else None

    return messages


def parse_conversations_file(path: str | Path) -> list[Conversation]:
    """Parse a conversations.json file and return a list of Conversation objects."""
    path = Path(path)
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)

    conversations = []
    for entry in raw:
        mapping = entry.get("mapping", {})
        messages = _extract_message_chain(mapping)

        if not messages:
            continue

        conv = Conversation(
            id=entry.get("conversation_id", entry.get("id", "")),
            title=entry.get("title", "Untitled"),
            create_time=entry.get("create_time"),
            update_time=entry.get("update_time"),
            messages=messages,
        )
        conversations.append(conv)

    return conversations


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python parse_export.py <path-to-conversations.json>")
        sys.exit(1)

    convos = parse_conversations_file(sys.argv[1])
    print(f"Parsed {len(convos)} conversations")
    for c in convos[:5]:
        print(f"  - \"{c.title}\" ({c.message_count()} messages, {c.total_text_length()} chars)")
