"""Tests for the one-time chat history redaction script."""

from __future__ import annotations

from typing import Any

from scripts.redact_history import redact_chats_collection


class FakeCollection:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self.docs = docs
        self.updated_ids: list[Any] = []

    def find(self, query: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        return list(self.docs)

    def update_one(self, filter_doc: dict[str, Any], update_doc: dict[str, Any]) -> None:
        target_id = filter_doc["_id"]
        self.updated_ids.append(target_id)
        for doc in self.docs:
            if doc["_id"] == target_id:
                doc.update(update_doc["$set"])


def test_redact_chats_collection_updates_only_changed_docs(capsys) -> None:
    fake_aws_key = "AKIA1234567890ABCDEF"
    collection = FakeCollection(
        [
            {"_id": "1", "content": "Clean message without secrets."},
            {"_id": "2", "content": f"Leaked key: {fake_aws_key}"},
            {"_id": "3", "content": ""},
        ]
    )

    changed = redact_chats_collection(collection)

    assert changed == 1
    assert collection.updated_ids == ["2"]
    assert collection.docs[0]["content"] == "Clean message without secrets."
    assert fake_aws_key not in collection.docs[1]["content"]
    assert "[REDACTED:aws_access_key]" in collection.docs[1]["content"]
    captured = capsys.readouterr()
    assert "1" in captured.out
