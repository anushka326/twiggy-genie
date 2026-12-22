import secrets

import pytest
from pydantic import SecretStr, ValidationError

from app.application import create_app
from app.core.config import Settings
from tests.conftest import ApiClient


@pytest.fixture
def client():
    config = Settings(_env_file=None, database_url=SecretStr("postgresql://localhost/unused"),
                      jwt_secret=SecretStr(secrets.token_urlsafe(32)))
    return ApiClient(create_app(config))


@pytest.mark.parametrize("changes", [
    {"diet": "egg"}, {"diet": "non-veg"}, {"allergens": ["invalid"]}, {"city": "London"},
    {"budget": 0}, {"budget": True}, {"budget": "500"}, {"budget": 1.5},
    {"user_id": "other"}, {"role": "admin"}, {"allergens": None},
])
def test_invalid_evaluator_payload(client, changes):
    data = {"diet": "veg", "allergens": [], "city": "Mumbai", "budget": 500, **changes}
    result = client.request("POST", "/api/eval/token", json=data)
    assert result.status_code == 422 and result.json()["ok"] is False


def test_validation_does_not_echo_input(client):
    password = secrets.token_urlsafe(4)
    result = client.request("POST", "/api/auth/signup", json={"email": "invalid", "password": password})
    assert result.status_code == 422
    assert password not in result.text and "invalid" not in result.text
    assert client.request("POST", "/api/eval/token", json={}).status_code == 422


def test_cors_and_rate_limit(client):
    for origin, status in (("http://localhost:5173", 200), ("https://untrusted.example", 400)):
        response = client.request("OPTIONS", "/api/auth/login",
                                  headers={"Origin": origin, "Access-Control-Request-Method": "POST"})
        assert response.status_code == status
    for _ in range(30):
        assert client.request("POST", "/api/auth/login", json={}).status_code == 422
    assert client.request("POST", "/api/auth/login", json={}).status_code == 429


def test_configuration_rejects_short_key():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="postgresql://localhost/unused", jwt_secret="short")
