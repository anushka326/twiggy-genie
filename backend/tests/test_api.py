import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.core.security import authenticate, passwords
from app.models.foundation import Profile, User

pytestmark = pytest.mark.postgres

EVAL = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}
PROFILE = {**EVAL, "address": "Test delivery point", "lat": 12.97, "lng": 77.59}


def signup(api, email="Student@Example.org"):
    payload = {"email": email, "password": secrets.token_urlsafe(20), "profile": PROFILE}
    result = api.request("POST", "/api/auth/signup", json=payload)
    assert result.status_code == 201
    assert "password" not in result.text
    return payload, result.json()


def test_service_endpoints(api):
    for path in ["/health", "/ready", "/docs", "/openapi.json"]:
        assert api.request("GET", path).status_code == 200
    schema = api.request("GET", "/openapi.json").json()
    assert set(schema["paths"]["/api/eval/token"]) == {"post"}
    assert set(schema["components"]["schemas"]["EvalToken"]["properties"]) == {"token"}
    assert set(schema["components"]["schemas"]["EvalProfile"]["required"]) == set(EVAL)


def test_signup_login_and_hashing(api, db):
    payload, result = signup(api)
    assert result["user"]["email"] == "student@example.org"
    stored = db.scalar(sa.select(User.password_hash).where(User.id == UUID(result["user"]["id"])))
    assert stored.startswith("$argon2id$") and passwords.verify(payload["password"], stored)
    payload["email"] = "STUDENT@example.org"
    duplicate = api.request("POST", "/api/auth/signup", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["error"]["code"] == "EMAIL_TAKEN"
    creds = {key: payload[key] for key in ("email", "password")}
    login = api.request("POST", "/api/auth/login", json=creds)
    assert login.status_code == 200 and "password" not in login.text
    me = api.request("GET", "/api/auth/me", token=login.json()["access_token"])
    assert me.json() == result["user"]
    bad = api.request("POST", "/api/auth/login", json={**creds, "password": "incorrect"})
    missing = api.request("POST", "/api/auth/login", json={**creds, "email": "absent@example.org"})
    assert bad.status_code == missing.status_code == 401
    assert bad.json() == missing.json()


def test_reject_foreign_expired_or_invalid_tokens(api, settings):
    _, user = signup(api)
    private_key = settings.jwt_secret.get_secret_value()
    claims = jwt.decode(user["access_token"], private_key, algorithms=["HS256"],
                        audience=settings.jwt_api_audience)
    cases = [
        None, "garbage",
        jwt.encode({**claims, "exp": datetime.now(UTC) - timedelta(minutes=2)}, private_key, "HS256"),
        jwt.encode({**claims, "aud": "unrecognized"}, private_key, "HS256"),
        jwt.encode({**claims, "iss": "other"}, private_key, "HS256"),
        jwt.encode(claims, secrets.token_urlsafe(32), "HS256"),
    ]
    for token in cases:
        response = api.request("GET", "/api/profile", token=token)
        assert response.status_code == 401
        assert response.headers.get("www-authenticate") == "Bearer"


def test_profile_changes_scoped_to_owner(api):
    _, one = signup(api)
    _, two = signup(api, "other@example.org")
    token = one["access_token"]
    original = api.request("GET", "/api/profile", token=token)
    assert original.status_code == 200 and original.json()["version"] == 1
    changed = {**PROFILE, "allergens": ["Tree Nut", "tree_nut"], "diet": "jain", "budget": 600}
    update = api.request("PUT", "/api/profile", token=token, json=changed)
    assert update.status_code == 200
    assert update.json()["allergens"] == ["tree_nut"]
    assert update.json()["version"] == 2 and update.json()["diet"] == "jain"
    patch = api.request("PATCH", "/api/me", token=token, json={"budget": 650})
    assert patch.status_code == 200 and patch.json()["version"] == 3
    assert api.request("GET", "/api/me", token=token).json()["budget"] == 650
    forged = api.request("PUT", "/api/profile", token=token,
                         json={**changed, "user_id": two["user"]["id"]})
    assert forged.status_code == 422
    mine = api.request("GET", "/api/profile?user_id=" + two["user"]["id"], token=token)
    assert mine.json()["budget"] == 650
    assert api.request("GET", "/api/profile", token=two["access_token"]).json() == original.json()


def test_invalid_profile(api):
    _, result = signup(api)
    for changes in [
        {"diet": "egg"}, {"allergens": ["unknown"]}, {"budget": -1}, {"budget": 0.5},
        {"address": " "}, {"lat": 91}, {"lng": -181}, {"city": "unknown"},
    ]:
        response = api.request("PUT", "/api/profile", json={**PROFILE, **changes},
                               token=result["access_token"])
        assert response.status_code == 422
    assert api.request("GET", "/api/profile", token=result["access_token"]).json()["version"] == 1


@pytest.mark.parametrize("diet", ["veg", "jain", "eggetarian", "nonveg"])
def test_evaluator_request_and_shared_mcp_dependency(api, db, settings, diet):
    payload = {**EVAL, "diet": diet}
    response = api.request("POST", "/api/eval/token", json=payload)
    assert response.status_code == 200 and set(response.json()) == {"token"}
    token = response.json()["token"]
    with Session(db, join_transaction_mode="create_savepoint") as session:
        user = authenticate(token, session, settings, ("mcp",))
        assert user.kind == "eval" and user.email is None and user.password_hash is None
        assert user.expires_at > datetime.now(UTC)
        saved = session.get(Profile, user.id)
        assert saved.approximate_location and saved.address is None
        assert all(getattr(saved, k) == v for k, v in payload.items())
        with pytest.raises(ApiError):
            authenticate(token, session, settings, ("api",))
    view = api.request("GET", "/api/profile", token=token)
    assert view.status_code == 200 and view.json()["approximate_location"] is True
    assert 12.9 < view.json()["lat"] < 13.05 and 77.51 < view.json()["lng"] < 77.66


def test_identical_evaluators_are_isolated(api):
    first, second = [api.request("POST", "/api/eval/token", json=EVAL).json()["token"]
                     for _ in range(2)]
    one = api.request("GET", "/api/auth/me", token=first).json()
    two = api.request("GET", "/api/auth/me", token=second).json()
    assert one["id"] != two["id"] and first != second
    assert one["kind"] == two["kind"] == "eval"
    assert api.request("PUT", "/api/profile", token=first, json=PROFILE).status_code == 401
    assert api.request("GET", "/api/auth/me?user_id=" + two["id"], token=first).json() == one
