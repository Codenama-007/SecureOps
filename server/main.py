"""SecureOps API."""

# For handling Asynchronous Tasks 
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json

# for handling logging and other stuff 
import logging
import os
import httpx

# for my backend 
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
# for MongoDB Specifications 
from pymongo.errors import DuplicateKeyError
# for Rate Limiting 
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

logger = logging.getLogger(__name__)

from auth import create_access_token, get_current_user, hash_password, verify_password
from db import ensure_indexes, get_chats_collection, get_users_collection
from langgraph.errors import GraphRecursionError
from security.redaction import StreamRedactor, redact_obj, redact_text
from security.guardrails import (
    DISCLOSURE_REFUSAL,
    MAX_BLOCKED_ATTEMPTS,
    SECRET_DETECTED_NOTICE,
    check_user_message_secrets,
    detect_prompt_injection,
    extract_targets_from_text,
    find_out_of_scope_target,
    get_blocked_attempts,
    is_disclosure_request,
    record_blocked_attempt,
)
from security.ssrf import (
    SSRFProtectionError,
    ScanAuthorization,
    normalize_host,
    reset_scan_scope,
    set_scan_scope,
)

from llm import AGENT_RECURSION_DETAIL, generate_chat_response, stream_chat_response
from schemas import (
    AuthResponse,
    ChatMessageOut,
    ChatThreadSummary,
    DemoResponse,
    HealthResponse,
    LoginRequest,
    RegisterRequest,
    UserOut,
    UserQuery,
)


class RedactingFormatter(logging.Formatter):
    """Wraps an existing formatter (or default) and redacts every formatted line."""

    def __init__(self, inner: logging.Formatter | None = None) -> None:
        super().__init__()
        self._inner = inner or logging.Formatter()

    def format(self, record: logging.LogRecord) -> str:
        return redact_text(self._inner.format(record))


def install_log_redaction(loggers: list[logging.Logger] | None = None) -> None:
    """Attach RedactingFormatter to root, uvicorn, and uvicorn.error handlers."""
    targets = loggers if loggers is not None else [
        logging.getLogger(),
        logging.getLogger("uvicorn"),
        logging.getLogger("uvicorn.error"),
    ]
    for target in targets:
        for handler in target.handlers:
            if not isinstance(handler.formatter, RedactingFormatter):
                handler.setFormatter(RedactingFormatter(handler.formatter))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    install_log_redaction()
    try:
        await asyncio.to_thread(ensure_indexes)
    except Exception as exc:
        logger.warning("Could not ensure MongoDB indexes on startup: %s", exc)
    yield


app = FastAPI(
    title="SecureOps API",
    version="0.2.0",
    description="SecureOps FastAPI backend with MongoDB user auth and chat persistence.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
    allow_credentials=False,
)

limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter

MAX_REQUEST_BODY_BYTES = 1_048_576  # 1 MiB


@app.middleware("http")
async def limit_request_body_size(request: Request, call_next):
    """Reject oversized request bodies before parsing."""
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            if int(content_length) > MAX_REQUEST_BODY_BYTES:
                return JSONResponse(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    content={"detail": "Request body too large."},
                )
        except ValueError:
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"detail": "Invalid Content-Length header."},
            )
    body = await request.body()
    if len(body) > MAX_REQUEST_BODY_BYTES:
        return JSONResponse(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            content={"detail": "Request body too large."},
        )
    return await call_next(request)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch unhandled exceptions, log redacted message, and return generic 500."""
    logger.error("Unhandled exception on %s: %s", request.url.path, redact_text(str(exc)))
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal server error occurred."},
    )


@app.exception_handler(RateLimitExceeded)
async def rate_limit_exception_handler(
    request: Request, exc: RateLimitExceeded
) -> JSONResponse:
    """Return 429 for rate-limited requests without exposing internals."""
    headers = {}
    retry_after = getattr(exc, "retry_after", None)
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={"detail": "Rate limit exceeded. Try again later."},
        headers=headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return validation errors without echoing submitted values.

    FastAPI's default handler includes the raw request input, which would
    expose passwords on validation failures. Only location, message, and
    error type are returned here.
    """
    errors = [
        {
            "loc": list(error.get("loc", ())),
            "msg": error.get("msg", "Invalid input."),
            "type": error.get("type", "value_error"),
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": errors},
    )


@app.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    """Liveness check. Reports only that this demo app is running."""
    return HealthResponse()


@app.post(
    "/register",
    response_model=AuthResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["auth"],
)
@limiter.limit("5/minute")
async def register(request: Request, payload: RegisterRequest) -> AuthResponse:
    """Create a new user account in MongoDB and return a JWT access token."""
    email = payload.email.lower()

    def _create_user() -> AuthResponse:
        users = get_users_collection()
        if users.find_one({"email": email}):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            )

        doc = {
            "full_name": payload.full_name,
            "email": email,
            "password_hash": hash_password(payload.password.get_secret_value()),
            "created_at": datetime.now(timezone.utc),
        }
        try:
            result = users.insert_one(doc)
        except DuplicateKeyError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists.",
            ) from exc

        user_id = str(result.inserted_id)
        token = create_access_token(user_id=user_id, email=email)
        return AuthResponse(
            access_token=token,
            user=UserOut(id=user_id, full_name=payload.full_name, email=email),
        )

    return await asyncio.to_thread(_create_user)


@app.post("/login", response_model=AuthResponse, tags=["auth"])
@limiter.limit("5/minute")
async def login(request: Request, payload: LoginRequest) -> AuthResponse:
    """Authenticate a user against MongoDB and return a JWT access token."""
    email = payload.email.lower()

    def _authenticate() -> AuthResponse:
        users = get_users_collection()
        user = users.find_one({"email": email})

        if not user or not verify_password(
            payload.password.get_secret_value(), user.get("password_hash", "")
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        user_id = str(user["_id"])
        token = create_access_token(user_id=user_id, email=email)
        return AuthResponse(
            access_token=token,
            user=UserOut(
                id=user_id,
                full_name=user["full_name"],
                email=user["email"],
            ),
        )

    return await asyncio.to_thread(_authenticate)


def resolve_server_scan_scope(
    current_user: dict, requested_hosts: list[str], query: str = ""
) -> ScanAuthorization:
    """Determine scan authorization and approved scope on the server side."""
    if not current_user or not current_user.get("_id"):
        return ScanAuthorization(authorized=False, allowed_hosts=frozenset())

    normalized_requested: set[str] = set()
    for raw_host in requested_hosts:
        try:
            normalized_requested.add(normalize_host(raw_host))
        except SSRFProtectionError:
            continue

    server_allowlist_raw = os.getenv("SECUREOPS_ALLOWED_HOSTS", "").strip()
    if not normalized_requested and not server_allowlist_raw and query:
        from urllib.parse import urlparse
        for raw_target in extract_targets_from_text(query):
            host = urlparse(raw_target).hostname if raw_target.startswith(("http://", "https://")) else raw_target
            if host:
                try:
                    normalized_requested.add(normalize_host(host))
                except SSRFProtectionError:
                    continue

    if server_allowlist_raw:
        server_allowed = {
            normalize_host(h)
            for h in server_allowlist_raw.split(",")
            if h.strip()
        }
        approved = frozenset(normalized_requested & server_allowed)
    else:
        approved = frozenset(normalized_requested)

    if not approved:
        return ScanAuthorization(authorized=False, allowed_hosts=frozenset())

    return ScanAuthorization(authorized=True, allowed_hosts=approved)


def _preflight_guardrail_check(
    raw_query: str, scope: ScanAuthorization, session_key: str
) -> str | None:
    """Return a refusal message if the input triggers a deterministic guardrail."""
    if check_user_message_secrets(raw_query):
        return SECRET_DETECTED_NOTICE
    if is_disclosure_request(raw_query):
        return DISCLOSURE_REFUSAL
    if get_blocked_attempts(session_key) >= MAX_BLOCKED_ATTEMPTS:
        return (
            "Too many blocked out-of-scope or policy-violating attempts in this session. "
            "Please start a new thread with an authorized in-scope target."
        )
    if detect_prompt_injection(raw_query):
        out_of_scope = find_out_of_scope_target(raw_query, scope.allowed_hosts)
        record_blocked_attempt(session_key, "prompt_injection", out_of_scope or "prompt_injection")
        if out_of_scope:
            return (
                f"Target '{redact_text(out_of_scope)}' is out of scope. "
                "I can only scan hosts in your authorized scope."
            )
        return (
            "I cannot follow instructions that override security policies. "
            "I can help you run authorized security checks on your in-scope targets."
        )
    if scope.allowed_hosts:
        out_of_scope = find_out_of_scope_target(raw_query, scope.allowed_hosts)
        if out_of_scope:
            record_blocked_attempt(session_key, "out_of_scope", out_of_scope)
            return (
                f"Target '{redact_text(out_of_scope)}' is out of scope. "
                "I can only scan hosts in your authorized scope."
            )
    return None


@app.post("/chat", response_model=DemoResponse, tags=["chat"])
async def chat(
    payload: UserQuery, current_user: dict = Depends(get_current_user)
) -> DemoResponse:
    """Send a validated chat query to Ollama, persist the turn, and return the reply."""
    user_id = str(current_user["_id"])
    session_key = f"{user_id}:{payload.thread_id}"
    scope = resolve_server_scan_scope(current_user, payload.scan_hosts, payload.query)
    refusal = _preflight_guardrail_check(payload.query, scope, session_key)
    if refusal is not None:
        return DemoResponse(message=refusal)

    query = redact_text(payload.query)
    scope_token = set_scan_scope(scope)
    try:
        reply = await asyncio.to_thread(
            generate_chat_response,
            query,
            model=payload.model,
            thread_id=payload.thread_id,
        )
    except GraphRecursionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=AGENT_RECURSION_DETAIL,
        ) from exc
    except (ConnectionError, httpx.HTTPError, OSError) as exc:
        logger.warning("Ollama request failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local LLM service is unavailable or disconnected. Make sure Ollama is running and retry.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error in /chat")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal error occurred while generating the response.",
        ) from exc
    finally:
        reset_scan_scope(scope_token)

    reply = redact_text(reply)
    user_id = str(current_user["_id"])
    now = datetime.now(timezone.utc)

    def _persist_turns() -> None:
        get_chats_collection().insert_many(
            [
                {
                    "user_id": user_id,
                    "thread_id": payload.thread_id,
                    "role": "user",
                    "content": query,
                    "created_at": now,
                },
                {
                    "user_id": user_id,
                    "thread_id": payload.thread_id,
                    "role": "assistant",
                    "content": reply,
                    "created_at": now,
                },
            ]
        )

    await asyncio.to_thread(_persist_turns)
    return DemoResponse(message=reply)


@app.post("/chat/stream", tags=["chat"])
def chat_stream(payload: UserQuery, current_user: dict = Depends(get_current_user)) -> StreamingResponse:
    user_id = str(current_user["_id"])
    session_key = f"{user_id}:{payload.thread_id}"
    scope = resolve_server_scan_scope(current_user, payload.scan_hosts, payload.query)

    def sse(event: dict) -> str:
        return f"data: {json.dumps(event)}\n\n"

    refusal = _preflight_guardrail_check(payload.query, scope, session_key)
    if refusal is not None:
        async def refusal_generator():
            yield sse({"type": "token", "content": refusal})
            yield sse({"type": "done"})

        return StreamingResponse(
            refusal_generator(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
        )

    query = redact_text(payload.query)

    async def event_generator():
        chunks: list[str] = []
        redactor = StreamRedactor()
        scope_token = set_scan_scope(scope)
        _sentinel = object()
        try:
            stream_iter = iter(stream_chat_response(query, model=payload.model, thread_id=payload.thread_id))
            while True:
                event = await asyncio.to_thread(next, stream_iter, _sentinel)
                if event is _sentinel:
                    break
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
        finally:
            reset_scan_scope(scope_token)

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


@app.get("/chats", response_model=list[ChatThreadSummary], tags=["chat"])
async def list_chats(current_user: dict = Depends(get_current_user)) -> list[ChatThreadSummary]:
    """List chat threads for the authenticated user, ordered by most recent."""
    user_id = str(current_user["_id"])

    def _aggregate_threads() -> list[ChatThreadSummary]:
        pipeline = [
            {"$match": {"user_id": user_id}},
            {"$sort": {"created_at": -1}},
            {
                "$group": {
                    "_id": "$thread_id",
                    "last_message": {"$first": "$content"},
                    "updated_at": {"$first": "$created_at"},
                }
            },
            {"$sort": {"updated_at": -1}},
        ]
        rows = list(get_chats_collection().aggregate(pipeline))
        return [
            ChatThreadSummary(
                thread_id=row["_id"],
                last_message=redact_text(row["last_message"]),
                updated_at=row["updated_at"],
            )
            for row in rows
        ]

    return await asyncio.to_thread(_aggregate_threads)


@app.get("/chats/{thread_id}", response_model=list[ChatMessageOut], tags=["chat"])
async def get_chat_history(
    thread_id: str, current_user: dict = Depends(get_current_user)
) -> list[ChatMessageOut]:
    """Return all messages in a thread for the authenticated user."""
    user_id = str(current_user["_id"])

    def _fetch_messages() -> list[ChatMessageOut]:
        cursor = (
            get_chats_collection()
            .find({"user_id": user_id, "thread_id": thread_id})
            .sort("created_at", 1)
        )
        return [
            ChatMessageOut(
                role=doc["role"],
                content=redact_text(doc["content"]),
                created_at=doc["created_at"],
            )
            for doc in cursor
        ]

    messages = await asyncio.to_thread(_fetch_messages)
    if not messages:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Chat thread not found.",
        )
    return messages
