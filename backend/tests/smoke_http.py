"""Exercise the actual loopback HTTP server with short-lived test data, then stop."""
import secrets
import sys
import threading
import time
from pathlib import Path

import httpx
import uvicorn

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.application import create_app
from app.core.config import load_settings
from scripts.seed_database import load_records, seed
from tests.conftest import temporary_schema


def verify(client):
    def call(method, path, status=200, data=None, token=None):
        headers = {"Authorization": "Bearer " + token} if token else {}
        response = client.request(method, path, json=data, headers=headers)
        print(method, path, response.status_code, flush=True)
        assert response.status_code == status
        return response

    assert "SwaggerUIBundle" in call("GET", "/docs").text
    assert "/api/eval/token" in call("GET", "/openapi.json").json()["paths"]
    assert call("GET", "/ready").json()["status"] == "ready"
    profile = dict(diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)
    member = dict(profile, address="Demo address", lat=12.97, lng=77.59)
    credentials = dict(email="demo@example.org", password=secrets.token_urlsafe(32))
    call("POST", "/api/auth/signup", 201, dict(credentials, profile=member))
    access = call("POST", "/api/auth/login", data=credentials).json()["access_token"]
    assert call("GET", "/api/profile", token=access).json()["budget"] == 500
    updated = call("PUT", "/api/profile", data=dict(member, budget=600), token=access)
    assert updated.json()["budget"] == 600
    result = call("POST", "/api/eval/token", data=profile).json()
    assert set(result) == {"token"}
    assert call("GET", "/api/auth/me", token=result["token"]).json()["kind"] == "eval"
    assert call("GET", "/api/profile", token=result["token"]).json()["budget"] == 500


def main():
    config = load_settings()
    with temporary_schema(config) as connection:
        seed(connection, load_records())
        app = create_app(config, connection)
        server = uvicorn.Server(uvicorn.Config(
            app, host="127.0.0.1", port=8000, log_level="warning", access_log=False,
        ))
        worker = threading.Thread(target=server.run, daemon=True)
        worker.start()
        try:
            for _ in range(100):
                if server.started or not worker.is_alive():
                    break
                time.sleep(0.1)
            if not server.started:
                raise RuntimeError("Cannot bind local port 8000.")
            with httpx.Client(base_url="http://localhost:8000", timeout=30, trust_env=False) as client:
                verify(client)
        finally:
            server.should_exit = True
            worker.join(timeout=10)
    print("HTTP checks passed. Test transaction rolled back.")


if __name__ == "__main__":
    main()
