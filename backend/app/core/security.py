"""Token authentication shared by REST and the future MCP adapter."""
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import unauthorized
from app.models.foundation import User

passwords = PasswordHash.recommended()
# Unknown addresses take the same expensive verification path as a bad password.
DUMMY_HASH = passwords.hash(secrets.token_urlsafe(32))


def token_expiry(settings: Settings) -> datetime:
    return datetime.now(UTC) + timedelta(minutes=settings.access_token_ttl_minutes)


def issue_token(user: User, settings: Settings) -> str:
    purpose = "mcp" if user.kind == "eval" else "api"
    audience = settings.jwt_mcp_audience if purpose == "mcp" else settings.jwt_api_audience
    return jwt.encode(
        {"sub": str(user.id), "iss": settings.jwt_issuer, "aud": audience,
         "purpose": purpose, "iat": datetime.now(UTC),
         "exp": user.expires_at or token_expiry(settings)},
        settings.jwt_secret.get_secret_value(), algorithm=settings.jwt_algorithm,
    )


def authenticate(token: str, session: Session, settings: Settings,
                 purposes: tuple[str, ...]) -> User:
    audiences = {"mcp": settings.jwt_mcp_audience, "api": settings.jwt_api_audience}
    try:
        claims = jwt.decode(
            token, settings.jwt_secret.get_secret_value(), algorithms=[settings.jwt_algorithm],
            issuer=settings.jwt_issuer, audience=[audiences[p] for p in purposes],
            options={"require": ["sub", "iss", "aud", "exp", "iat", "purpose"]},
        )
        purpose = claims["purpose"]
        if purpose not in purposes or claims["aud"] != audiences[purpose]:
            raise unauthorized()
        subject = UUID(claims["sub"])
    except (jwt.InvalidTokenError, TypeError, ValueError, AttributeError, OverflowError):
        raise unauthorized() from None
    user = session.get(User, subject)
    if not user or (user.kind == "eval" and purpose != "mcp"):
        raise unauthorized()
    if user.expires_at is not None and user.expires_at <= datetime.now(UTC):
        raise unauthorized()
    return user
