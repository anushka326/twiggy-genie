from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApiError, unauthorized
from app.core.security import DUMMY_HASH, issue_token, passwords, token_expiry
from app.models.foundation import Profile, Restaurant, User
from app.services.cart import invalidate
from app.schemas.accounts import AuthResponse, Credentials, EvalProfile, MemberProfile, ProfilePatch, Signup


def create_account(session: Session, user: User, profile: dict) -> None:
    try:
        session.add(user)
        session.flush()
        session.add(Profile(user_id=user.id, **profile))
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if user.kind == "member" and getattr(exc.orig, "sqlstate", None) == "23505":
            raise ApiError(409, "EMAIL_TAKEN", "Email already registered.") from None
        raise


def signup(session: Session, data: Signup, settings: Settings) -> AuthResponse:
    user = User(kind="member", email=data.email,
                password_hash=passwords.hash(data.password.get_secret_value()))
    create_account(session, user, dict(data.profile.model_dump(), approximate_location=False))
    return AuthResponse(user=user, access_token=issue_token(user, settings))


def login(session: Session, data: Credentials, settings: Settings) -> AuthResponse:
    user = session.scalar(select(User).where(User.email == data.email, User.kind == "member"))
    verified = passwords.verify(data.password.get_secret_value(),
                                user.password_hash if user else DUMMY_HASH)
    if not verified or not user:
        raise unauthorized()
    return AuthResponse(user=user, access_token=issue_token(user, settings))


def evaluator_token(session: Session, data: EvalProfile, settings: Settings) -> str:
    # The organizer provides city only. The v1 restaurant centroid is an estimate.
    lat, lng = session.execute(
        select(func.avg(Restaurant.lat), func.avg(Restaurant.lng)).where(Restaurant.city == data.city)
    ).one()
    if lat is None or lng is None:
        raise ApiError(503, "CATALOGUE_UNAVAILABLE", "City catalogue is unavailable.")
    user = User(kind="eval", expires_at=token_expiry(settings))
    create_account(session, user, dict(data.model_dump(), lat=lat.quantize(Decimal("0.00001")),
                                      lng=lng.quantize(Decimal("0.00001")), approximate_location=True))
    return issue_token(user, settings)


def own_profile(session: Session, user: User) -> Profile:
    profile = session.get(Profile, user.id)
    if profile is None:
        raise ApiError(404, "NOT_FOUND", "Profile unavailable.")
    return profile


def update_profile(session: Session, user: User, data: MemberProfile | ProfilePatch) -> Profile:
    if user.kind != "member":
        raise ApiError(403, "FORBIDDEN", "Evaluator profiles are read-only.")
    changes = data.model_dump(exclude_unset=True)
    if not changes:
        raise ApiError(422, "INVALID_INPUT", "Supply at least one change.")
    location = {"address", "city", "lat", "lng"}
    if changes.keys() & location and not location.issubset(changes):
        raise ApiError(422, "INVALID_INPUT", "Update address, city and coordinates together.")
    profile = session.get(Profile, user.id, with_for_update=True)
    if profile is None:
        raise ApiError(404, "NOT_FOUND", "Profile unavailable.")
    for field, value in changes.items():
        setattr(profile, field, value)
    profile.version += 1
    invalidate(session, user.id)
    session.flush()
    session.refresh(profile)
    session.commit()
    return profile
