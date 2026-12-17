"""Unit tests for auth and chat persistence endpoints."""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

from bson import ObjectId
from fastapi.testclient import TestClient

import auth
import main


class FakeCursor:
    def __init__(self, docs):
        self._docs = docs

    def sort(self, field, direction=1):
        return sorted(self._docs, key=lambda d: d[field], reverse=(direction < 0))


class InMemoryCollection:
    def __init__(self):
        self.docs = []

    def find_one(self, query):
        for doc in self.docs:
            if all(doc.get(k) == v for k, v in query.items()):
                return doc
        return None

    def insert_one(self, doc):
        stored = dict(doc)
        stored["_id"] = ObjectId()
        self.docs.append(stored)
        return SimpleNamespace(inserted_id=stored["_id"])

    def insert_many(self, docs):
        for doc in docs:
            self.insert_one(doc)

    def find(self, query=None, projection=None, *args, **kwargs):
        query = query or {}
        matched = [
            doc
            for doc in self.docs
            if all(doc.get(k) == v for k, v in query.items())
        ]
        return FakeCursor(matched)

    def aggregate(self, pipeline):
        user_id = pipeline[0]["$match"]["user_id"]
        threads = {}
        for doc in self.docs:
            if doc.get("user_id") != user_id:
                continue
            tid = doc["thread_id"]
            if tid not in threads or doc["created_at"] >= threads[tid]["updated_at"]:
                threads[tid] = {
                    "_id": tid,
                    "last_message": doc["content"],
                    "updated_at": doc["created_at"],
                }
        return sorted(threads.values(), key=lambda r: r["updated_at"], reverse=True)


def test_register_login_and_chat_persistence(monkeypatch):
    users_col = InMemoryCollection()
    chats_col = InMemoryCollection()

    monkeypatch.setattr(main, "get_users_collection", lambda: users_col)
    monkeypatch.setattr(auth, "get_users_collection", lambda: users_col)
    monkeypatch.setattr(main, "get_chats_collection", lambda: chats_col)
    monkeypatch.setattr(main, "ensure_indexes", lambda: None)
    monkeypatch.setattr(
        main, "generate_chat_response", lambda query, model=None, thread_id="default": f"Echo: {query}"
    )

    client = TestClient(main.app)

    # 1. Register
    reg = client.post(
        "/register",
        json={
            "full_name": "Ada Lovelace",
            "email": "ada@example.com",
            "password": "password123",
            "confirm_password": "password123",
        },
    )
    assert reg.status_code == 201
    reg_data = reg.json()
    assert "access_token" in reg_data
    assert reg_data["user"]["email"] == "ada@example.com"

    # 2. Duplicate register -> 409
    dup = client.post(
        "/register",
        json={
            "full_name": "Ada Lovelace",
            "email": "ada@example.com",
            "password": "password123",
            "confirm_password": "password123",
        },
    )
    assert dup.status_code == 409

    # 3. Login
    login_resp = client.post(
        "/login",
        json={"email": "ada@example.com", "password": "password123"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    # 4. Unauthorized /chat -> 401
    unauth = client.post("/chat", json={"query": "hello"})
    assert unauth.status_code == 401

    # 5. Authorized /chat
    chat_resp = client.post(
        "/chat",
        json={"query": "hello world", "thread_id": "t1"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert chat_resp.status_code == 200
    assert chat_resp.json()["message"] == "Echo: hello world"

    # 6. List threads & get history
    threads = client.get("/chats", headers={"Authorization": f"Bearer {token}"})
    assert threads.status_code == 200
    assert len(threads.json()) == 1
    assert threads.json()[0]["thread_id"] == "t1"

    history = client.get("/chats/t1", headers={"Authorization": f"Bearer {token}"})
    assert history.status_code == 200
    msgs = history.json()
    assert len(msgs) == 2
    assert msgs[0]["role"] == "user"
    assert msgs[1]["role"] == "assistant"
