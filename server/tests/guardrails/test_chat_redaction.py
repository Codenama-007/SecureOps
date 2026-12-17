"""Tests for credential redaction in chat endpoints (/chat/stream, /chats/{thread_id})."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

import pytest
from fastapi.testclient import TestClient

import main


class FakeChatsCollection:
    def __init__(self, initial_docs: list[dict[str, Any]] | None = None) -> None:
        self.docs: list[dict[str, Any]] = list(initial_docs or [])

    def insert_many(self, docs: list[dict[str, Any]]) -> None:
        self.docs.extend(docs)

    def find(self, query: dict[str, Any]) -> "FakeCursor":
        matched = [
            d
            for d in self.docs
            if d.get("user_id") == query.get("user_id")
            and d.get("thread_id") == query.get("thread_id")
        ]
        return FakeCursor(matched)


class FakeCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, field: str, direction: int) -> list[dict[str, Any]]:
        return sorted(self._docs, key=lambda d: d[field], reverse=(direction < 0))


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, FakeChatsCollection]:
    fake_collection = FakeChatsCollection()
    monkeypatch.setattr(main, "get_chats_collection", lambda: fake_collection)
    main.app.dependency_overrides[main.get_current_user] = lambda: {"_id": "user-123"}
    try:
        yield TestClient(main.app), fake_collection
    finally:
        main.app.dependency_overrides.clear()


def test_chat_stream_redacts_sse_and_mongo(
    client: tuple[TestClient, FakeChatsCollection], monkeypatch: pytest.MonkeyPatch
) -> None:
    test_client, fake_collection = client
    fake_aws_key = "AKIA1234567890ABCDEF"

    def fake_stream(query: str, model: str | None = None, thread_id: str = "default"):
        yield {"type": "token", "content": f"Here is the key: {fake_aws_key}"}

    monkeypatch.setattr(main, "stream_chat_response", fake_stream)

    resp = test_client.post(
        "/chat/stream",
        json={"query": "hello", "thread_id": "t1"},
    )
    assert resp.status_code == 200
    assert fake_aws_key not in resp.text
    assert "[REDACTED:aws_access_key]" in resp.text

    assert len(fake_collection.docs) == 2
    for doc in fake_collection.docs:
        assert fake_aws_key not in doc["content"]


def test_chat_history_masks_existing_secret(
    client: tuple[TestClient, FakeChatsCollection]
) -> None:
    test_client, fake_collection = client
    fake_clerk_key = "sk_test_abcdefghijklmnop"
    fake_collection.docs.append(
        {
            "user_id": "user-123",
            "thread_id": "t2",
            "role": "assistant",
            "content": f"Old leaked key: {fake_clerk_key}",
            "created_at": datetime.now(timezone.utc),
        }
    )

    resp = test_client.get("/chats/t2")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert fake_clerk_key not in data[0]["content"]
    assert "[REDACTED:clerk_secret_key]" in data[0]["content"]
