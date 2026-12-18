"""Pydantic schemas for the SecureOps demo API.

These models validate request bodies only. Nothing is persisted, hashed, or
authenticated. Passwords use ``SecretStr`` so they are masked in ``repr()``
and cannot leak through accidental logging.
"""

from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128


class HealthResponse(BaseModel):
    """Response body for the health check."""

    status: str = "ok"


class LoginRequest(BaseModel):
    """Login payload. Validated only; never authenticated."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: SecretStr

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        password = value.get_secret_value()
        if not password:
            raise ValueError("Password is required.")
        if len(password) > PASSWORD_MAX_LENGTH:
            raise ValueError(
                f"Password must be {PASSWORD_MAX_LENGTH} characters or fewer."
            )
        return value


class RegisterRequest(BaseModel):
    """Registration payload. Validated only; no account is created."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: SecretStr
    confirm_password: SecretStr

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, value: str) -> str:
        name = value.strip()
        if len(name) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        return name

    @field_validator("password", "confirm_password")
    @classmethod
    def validate_password(cls, value: SecretStr) -> SecretStr:
        password = value.get_secret_value()
        if len(password) < PASSWORD_MIN_LENGTH:
            raise ValueError(
                f"Password must be at least {PASSWORD_MIN_LENGTH} characters."
            )
        if len(password) > PASSWORD_MAX_LENGTH:
            raise ValueError(
                f"Password must be {PASSWORD_MAX_LENGTH} characters or fewer."
            )
        return value

    @model_validator(mode="after")
    def passwords_match(self) -> "RegisterRequest":
        if self.password.get_secret_value() != self.confirm_password.get_secret_value():
            raise ValueError("Passwords do not match.")
        return self


class DemoResponse(BaseModel):
    """Generic response for demo-only endpoints."""

    message: str


class UserQuery(BaseModel):
    """Chat query payload."""

    model_config = ConfigDict(extra="forbid")

    query: str = Field(min_length=1, max_length=4000)
    model: str | None = Field(default=None, min_length=1, max_length=120)
    thread_id: str = Field(default="default", min_length=1, max_length=128)
    scan_hosts: list[str] = Field(default_factory=list, max_length=20)

    @field_validator("scan_hosts")
    @classmethod
    def validate_scan_hosts(cls, value: list[str]) -> list[str]:
        for host in value:
            if not isinstance(host, str) or len(host.strip()) == 0 or len(host) > 255:
                raise ValueError("Each scan host must be 1 to 255 characters.")
        return value

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("Query must not be empty.")
        return text


class UserOut(BaseModel):
    """Public user representation."""

    id: str
    full_name: str
    email: EmailStr


class AuthResponse(BaseModel):
    """Response returned on successful registration or login."""

    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ChatMessageOut(BaseModel):
    """A single persisted chat message."""

    role: str
    content: str
    created_at: datetime


class ChatThreadSummary(BaseModel):
    """Summary of a user's chat thread."""

    thread_id: str
    last_message: str
    updated_at: datetime
