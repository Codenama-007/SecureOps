"""Unit tests for server/db.py."""

from unittest.mock import MagicMock, patch
from pymongo.errors import ConnectionFailure

import db


def test_ping_database_success(monkeypatch):
    db._client = None
    monkeypatch.setenv("mongodb_url", "mongodb://localhost:27017/secureops")
    mock_client = MagicMock()
    with patch("db.MongoClient", return_value=mock_client):
        assert db.ping_database() is True
        mock_client.admin.command.assert_called_once_with("ping")


def test_ping_database_failure(monkeypatch):
    db._client = None
    monkeypatch.setenv("mongodb_url", "mongodb://localhost:27017/secureops")
    mock_client = MagicMock()
    mock_client.admin.command.side_effect = ConnectionFailure("unreachable")
    with patch("db.MongoClient", return_value=mock_client):
        assert db.ping_database() is False


def test_ping_database_missing_env(monkeypatch):
    db._client = None
    monkeypatch.delenv("mongodb_url", raising=False)
    assert db.ping_database() is False
