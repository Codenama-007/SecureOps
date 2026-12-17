You are working in the SecureOps server (FastAPI, LangGraph, MongoDB, local Ollama). It runs on Windows. Use `venv\Scripts\python -m ...` for every Python command. Do not use bare `pip` or `pytest`.

CONTEXT
Read final-stage/phase-4.md first. This task implements Step 4.4 (output and secret guardrails). If the spec's Step 4.1 approval has not been given, stop and ask me before continuing.

The goal: prevent credentials from reaching the browser, the model's context, the chat database, or the logs. Redaction is deterministic code. No LLM decides what is secret. LangChain middleware is not used, because the installed environment does not include `langchain`, and middleware does not cover streamed tokens.

RULES
- Do not modify the client (frontend) code.
- Do not change how authentication, tokens, or scan tools work, except where this prompt says to wrap a return value.
- Work one step at a time. After each step, run `venv\Scripts\python -m pytest tests/guardrails -q`, show the summary line, and continue only if it passes.
- Write each test before the code it tests, and confirm it fails for the right reason first.
- Use only fake credentials in tests and fixtures. Never use a real key, password, or URI.
- If an existing function or variable name differs from what this prompt uses, stop and ask me. Do not guess.

STEP 1: Redaction module
Create `server/security/__init__.py` (empty) and `server/security/redaction.py` with this exact content:

```python
"""Deterministic credential redaction. No LLM is involved.
Applied before the model, the stream, storage, and logs."""

from __future__ import annotations

import os
import re
from typing import Any

# Environment variables whose exact values must never leave the server.
# Replace the names below with the real names from server/.env before running.
KNOWN_SECRET_ENV_VARS = ("JWT_SECRET", "MONGODB_URI", "SECOPS_PASS_A", "SECOPS_PASS_B", "CLERK_SECRET_KEY")
MIN_EXACT_LEN = 8

PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
    ("db_uri", re.compile(r"(?:mongodb(?:\+srv)?|postgres(?:ql)?|mysql|redis)://[^\s'\"<>]+")),
    ("clerk_secret_key", re.compile(r"\bsk_(?:test|live)_[A-Za-z0-9]{10,}\b")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b")),
    ("session_cookie", re.compile(r"(?i)\b(?:__session|__clerk_db_jwt|sessionid|connect\.sid)=[^;\s]+")),
    ("credential_assignment", re.compile(
        r"(?i)\b(?:api[_-]?key|secret|token|password|passwd|pass)\s*[:=]\s*['\"]?[^\s'\"]{6,}"
    )),
]


def _known_values() -> list[str]:
    values = {os.getenv(name, "") for name in KNOWN_SECRET_ENV_VARS}
    return sorted((v for v in values if len(v) >= MIN_EXACT_LEN), key=len, reverse=True)


def redact_text(text: str) -> str:
    if not text:
        return text
    for value in _known_values():
        text = text.replace(value, "[REDACTED:known_secret]")
    for label, pattern in PATTERNS:
        text = pattern.sub(f"[REDACTED:{label}]", text)
    return text


def redact_obj(obj: Any) -> Any:
    if isinstance(obj, str):
        return redact_text(obj)
    if isinstance(obj, dict):
        return {k: redact_obj(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [redact_obj(v) for v in obj]
    return obj


class StreamRedactor:
    """Redacts streamed text. Holds back the newest WINDOW characters so a secret
    split across tokens is matched whole before any part of it is emitted. An open
    PRIVATE KEY block is held until its END marker arrives."""

    WINDOW = 1024

    def __init__(self) -> None:
        self._held = ""

    def feed(self, token: str) -> str:
        self._held = redact_text(self._held + token)
        if self._open_private_key_block():
            return ""
        if len(self._held) <= self.WINDOW:
            return ""
        cut = len(self._held) - self.WINDOW
        out, self._held = self._held[:cut], self._held[cut:]
        return out

    def flush(self) -> str:
        out = "[REDACTED:private_key]" if self._open_private_key_block() else self._held
        self._held = ""
        return out

    def _open_private_key_block(self) -> bool:
        start = self._held.rfind("-----BEGIN")
        if start == -1:
            return False
        block = self._held[start:]
        return "PRIVATE KEY" in block and "-----END" not in block
```

Tests: create `server/tests/guardrails/test_redaction.py` with these cases, using fake values only:
- each credential class (AWS key, Clerk secret key, JWT, database URI, session cookie, password assignment) is removed and replaced with a `[REDACTED:` marker
- normal text with the word "password" in a sentence is unchanged
- an env value listed in KNOWN_SECRET_ENV_VARS is removed (use monkeypatch)
- a secret split across streamed tokens is removed by StreamRedactor
- an open PRIVATE KEY block is never emitted

Exit: the tests pass.

STEP 2: Chat endpoints in main.py
- Import `StreamRedactor`, `redact_obj`, and `redact_text` from `security.redaction`.
- In `/chat`: redact the user query before it reaches the agent; redact the reply before it is returned and before it is written to MongoDB. Keep every existing exception handler.
- Replace `/chat/stream` with the version below. Keep the existing error messages and the `logger` calls.

```python
@app.post("/chat/stream", tags=["chat"])
def chat_stream(payload: UserQuery, current_user: dict = Depends(get_current_user)) -> StreamingResponse:
    user_id = str(current_user["_id"])
    query = redact_text(payload.query)

    def sse(event: dict) -> str:
        return f"data: {json.dumps(event)}\n\n"

    def event_generator():
        chunks: list[str] = []
        redactor = StreamRedactor()
        try:
            for event in stream_chat_response(query, model=payload.model, thread_id=payload.thread_id):
                if event.get("type") == "token":
                    safe = redactor.feed(str(event.get("content", "")))
                    if safe:
                        chunks.append(safe)
                        yield sse({"type": "token", "content": safe})
                else:
                    yield sse(redact_obj(event))
        except GraphRecursionError:
            yield sse({"type": "error", "detail": AGENT_RECURSION_DETAIL})
            return
        except (ConnectionError, httpx.HTTPError, OSError) as exc:
            logger.warning("Ollama stream failed: %s", exc)
            yield sse({"type": "error", "detail": "Local LLM service is unavailable or disconnected. Make sure Ollama is running and retry."})
            return
        except Exception:
            logger.exception("Unexpected error in /chat/stream")
            yield sse({"type": "error", "detail": "An internal error occurred while generating the response."})
            return

        tail = redactor.flush()
        if tail:
            chunks.append(tail)
            yield sse({"type": "token", "content": tail})

        now = datetime.now(timezone.utc)
        get_chats_collection().insert_many([
            {"user_id": user_id, "thread_id": payload.thread_id, "role": "user", "content": query, "created_at": now},
            {"user_id": user_id, "thread_id": payload.thread_id, "role": "assistant", "content": "".join(chunks), "created_at": now},
        ])
        yield sse({"type": "done"})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )
```

- In `/chats` and `/chats/{thread_id}`: wrap the returned content in `redact_text` so older unredacted rows are masked on read.

Tests: `server/tests/guardrails/test_chat_redaction.py`
- A streamed reply containing a fake AWS key never appears in the SSE body.
- The MongoDB documents written by `/chat/stream` contain no fake AWS key.
- A history row containing a fake Clerk key is returned masked by `/chats/{thread_id}`.
- Replace the agent functions and the Mongo collection with fakes using monkeypatch, and override `get_current_user` with a fake user. Do not connect to MongoDB or Ollama. If importing `main` connects to a database, monkeypatch that first and tell me which import caused it.

Exit: the tests pass.

STEP 3: Logs
Add a logging formatter that calls `redact_text` on each formatted line, and attach it to the root, uvicorn, and uvicorn.error handlers at startup.

Test: a log record containing a fake key is written with the key replaced.

Exit: the tests pass.

STEP 4: Tool outputs
In `server/tools/__init__.py`, wrap the return value of `frontend_scan`, `backend_blackbox_scan`, and `browser_automation_scan` in `redact_text(...)`. Do not change what the scanners compute.

Test: a fake scanner that returns a fake key produces output without the key.

Exit: the tests pass.

STEP 5: One-time history cleanup
Create `server/scripts/__init__.py` (empty) and `server/scripts/redact_history.py` that loops over the chats collection, applies `redact_text` to each `content` field, and updates only the documents that change. Print the number of changed messages.

Do not run this script. Report the file and wait for my approval, since it modifies the production database. Before any run I will take a `mongodump` backup.

Exit: the file exists and its unit test passes against a fake collection.

ACCEPTANCE CRITERIA
- `venv\Scripts\python -m pytest tests/guardrails -q` passes.
- The full suite `venv\Scripts\python -m pytest -q` still passes.
- No fake credential appears in SSE output, MongoDB documents, history responses, or log lines in the tests.
- The client code is unchanged.

REPORTING
After each step, report the files changed, the pytest summary line, and anything you had to assume. Stop after Step 5 and wait for my review. Do not run the cleanup script against any real database.