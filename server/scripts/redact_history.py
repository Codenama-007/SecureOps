"""One-time script to redact credentials in existing MongoDB chat history.
Do NOT run without taking a mongodump backup first."""

from __future__ import annotations

from typing import Any

from db import get_chats_collection
from security.redaction import redact_text


def redact_chats_collection(collection: Any) -> int:
    """Redact `content` on every document in `collection`; update only changed docs."""
    changed = 0
    for doc in collection.find({}):
        content = doc.get("content")
        if not isinstance(content, str):
            continue
        redacted = redact_text(content)
        if redacted != content:
            collection.update_one({"_id": doc["_id"]}, {"$set": {"content": redacted}})
            changed += 1
    print(f"Redacted {changed} chat messages.")
    return changed


def main() -> None:
    redact_chats_collection(get_chats_collection())


if __name__ == "__main__":
    main()
