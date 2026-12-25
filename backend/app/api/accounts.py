from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import get_session
from app.core.errors import unauthorized
from app.core.security import authenticate
from app.models.foundation import User
from app.schemas.accounts import (
    AuthResponse, Credentials, EvalProfile, EvalToken, Identity, MemberProfile,
    ProfilePatch, ProfileView, Signup,
)
from app.services import accounts, memory
from app.agent.provider import status

router = APIRouter(prefix="/api", tags=["Accounts"])
# These handlers return complete values. Release the transaction before sending
# the response so a follow-up chat turn never overlaps dependency teardown.
Database = Annotated[Session, Depends(get_session, scope="function")]
Bearer = Annotated[HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))]


def settings(request: Request) -> Settings:
    return request.app.state.settings


Config = Annotated[Settings, Depends(settings)]


def identity_reader(credentials: Bearer, db: Database, config: Config) -> User:
    # Both authenticated member and evaluator identities can order and inspect themselves.
    if not credentials:
        raise unauthorized()
    return authenticate(credentials.credentials, db, config, ("api", "mcp"))


def current_member(credentials: Bearer, db: Database, config: Config) -> User:
    if not credentials:
        raise unauthorized()
    return authenticate(credentials.credentials, db, config, ("api",))


Reader = Annotated[User, Depends(identity_reader)]
Member = Annotated[User, Depends(current_member)]


@router.post("/auth/signup", status_code=201)
def signup(data: Signup, db: Database, config: Config) -> AuthResponse:
    return accounts.signup(db, data, config)


@router.post("/auth/login")
def login(data: Credentials, db: Database, config: Config) -> AuthResponse:
    return accounts.login(db, data, config)


@router.get("/auth/me", response_model=Identity)
def whoami(user: Reader):
    return user


@router.get("/genie/status")
def provider_status(request: Request, user: Reader):
    return status(request.app.state.provider)


@router.get("/profile", response_model=ProfileView)
@router.get("/me", response_model=ProfileView)
def profile(db: Database, user: Reader):
    return accounts.own_profile(db, user)


@router.get("/me/memory")
def preferences(db: Database, user: Member) -> memory.Memory:
    return memory.snapshot(db, user.id)


def save_memory(db, user, edit):
    memory.update(db, user.id, edit)
    result = memory.snapshot(db, user.id)
    db.commit()
    return result


@router.patch("/me/memory")
def save_preferences(data: memory.EditMemory, db: Database, user: Member) -> memory.Memory:
    return save_memory(db, user, data)


@router.delete("/me/memory")
def forget(db: Database, user: Member) -> memory.Memory:
    return save_memory(db, user, None)


@router.put("/profile", response_model=ProfileView)
def replace_profile(data: MemberProfile, db: Database, user: Member):
    return accounts.update_profile(db, user, data)


@router.patch("/me", response_model=ProfileView)
def patch_profile(data: ProfilePatch, db: Database, user: Member):
    return accounts.update_profile(db, user, data)


@router.post("/eval/token")
def evaluation_token(data: EvalProfile, db: Database, config: Config) -> EvalToken:
    """Create a new isolated evaluator account and issue its MCP bearer."""
    return EvalToken(token=accounts.evaluator_token(db, data, config))
