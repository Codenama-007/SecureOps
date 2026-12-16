"""SecureOps API."""

# For handling Asynchronous Tasks 
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import json

# for handling logging and other stuff 
import logging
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


@asynccontextmanager
async def lifespan(_app: FastAPI):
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


@app.post("/chat", response_model=DemoResponse, tags=["chat"])
async def chat(
    payload: UserQuery, current_user: dict = Depends(get_current_user)
) -> DemoResponse:
    """Send a validated chat query to Ollama, persist the turn, and return the reply."""
    try:
        reply = await asyncio.to_thread(
            generate_chat_response,
            payload.query,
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

    user_id = str(current_user["_id"])
    now = datetime.now(timezone.utc)

    def _persist_turns() -> None:
        get_chats_collection().insert_many(
            [
                {
                    "user_id": user_id,
                    "thread_id": payload.thread_id,
                    "role": "user",
                    "content": payload.query,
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
async def chat_stream(
    payload: UserQuery, current_user: dict = Depends(get_current_user)
) -> StreamingResponse:
    """Stream agent status, tool usage, and response tokens over SSE."""
    user_id = str(current_user["_id"])

    def event_generator():
        chunks: list[str] = []
        try:
            for event in stream_chat_response(
                payload.query, model=payload.model, thread_id=payload.thread_id
            ):
                if event.get("type") == "error":
                    yield f"data: {json.dumps(event)}\n\n"
                    return
                if event.get("type") == "token":
                    chunks.append(str(event.get("content", "")))
                yield f"data: {json.dumps(event)}\n\n"
        except GraphRecursionError:
            yield f"data: {json.dumps({'type': 'error', 'detail': AGENT_RECURSION_DETAIL})}\n\n"
            return
        except (ConnectionError, httpx.HTTPError, OSError) as exc:
            logger.warning("Ollama stream failed: %s", exc)
            yield f"data: {json.dumps({'type': 'error', 'detail': 'Local LLM service is unavailable or disconnected. Make sure Ollama is running and retry.'})}\n\n"
            return
        except Exception:
            logger.exception("Unexpected error in /chat/stream")
            yield f"data: {json.dumps({'type': 'error', 'detail': 'An internal error occurred while generating the response.'})}\n\n"
            return

        reply = "".join(chunks)
        now = datetime.now(timezone.utc)
        get_chats_collection().insert_many(
            [
                {
                    "user_id": user_id,
                    "thread_id": payload.thread_id,
                    "role": "user",
                    "content": payload.query,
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
        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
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
                last_message=row["last_message"],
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
                content=doc["content"],
                created_at=doc["created_at"],
            )
            for doc in cursor
        ]

    return await asyncio.to_thread(_fetch_messages)
