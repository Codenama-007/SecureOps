"""SecureOps demo API.

The ``/login`` and ``/register`` endpoints validate their payloads with
Pydantic, but they do not create accounts, authenticate anyone, store data,
or issue sessions. Every response is explicitly labelled as a demo.
"""

import logging

import httpx
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)

from llm import generate_chat_response
from schemas import (
    DemoResponse,
    HealthResponse,
    LoginRequest,
    RegisterRequest,
    UserQuery,
)

app = FastAPI(
    title="SecureOps API (Demo)",
    version="0.1.0",
    description=(
        "Demo-only FastAPI endpoints. No authentication, database, or "
        "persistence is connected."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_methods=["POST", "OPTIONS"],
    allow_headers=["Content-Type"],
    allow_credentials=False,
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
    response_model=DemoResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["auth"],
)
def register(payload: RegisterRequest) -> DemoResponse:
    """Validate a registration payload without creating an account.

    The payload is intentionally not stored, hashed, returned, or logged.
    """
    return DemoResponse(
        message="Demo only — no account was created and no data was stored."
    )


@app.post("/login", response_model=DemoResponse, tags=["auth"])
def login(payload: LoginRequest) -> DemoResponse:
    """Validate credentials without authenticating or creating a session."""
    return DemoResponse(
        message=(
            "Demo only — no authentication was performed and no session "
            "was created."
        )
    )


@app.post("/chat", response_model=DemoResponse, tags=["chat"])
def chat(payload: UserQuery) -> DemoResponse:
    """Send a validated chat query to the local Ollama model and return its reply."""
    try:
        reply = generate_chat_response(
            payload.query, model=payload.model, thread_id=payload.thread_id
        )
    except (ConnectionError, httpx.ConnectError, OSError) as exc:
        logger.warning("Ollama connection failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local LLM service is unavailable. Make sure Ollama is running.",
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error in /chat")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal error occurred while generating the response.",
        ) from exc
    return DemoResponse(message=reply)
