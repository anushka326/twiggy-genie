"""Location estimates use the same origin and trip for all eligible dishes."""
from types import SimpleNamespace

import pytest

from app.core.errors import ApiError
from app.guardrails.commerce import travel


def point(lat, lng):
    return SimpleNamespace(lat=lat, lng=lng)


def test_haversine_and_eta_rounding():
    origin = point(0, 0)
    assert travel(origin, origin, 20) == (0, 0)
    assert travel(origin, point(0, 1), 20) == (111.195, 334)
    assert travel(point(0, 179.5), point(0, -179.5), 20) == (111.195, 334)


@pytest.mark.parametrize("bad", [(None, 0), (float("nan"), 0), (0, float("inf")),
                                 (91, 0), (-91, 0), (0, 181), (0, -181)])
def test_invalid_origin_or_destination(bad):
    for endpoints in [(point(*bad), point(0, 0)), (point(0, 0), point(*bad))]:
        with pytest.raises(ApiError) as exc:
            travel(*endpoints, 20)
        assert exc.value.code == "LOCATION_REQUIRED"


@pytest.mark.postgres
def test_distance_ranking_pagination_and_profile_change(api):
    profile = dict(city="Pune", address="Synthetic test pin", lat=18.51363, lng=73.91021,
                   diet="nonveg", budget=3500, allergens=[])
    response = api.request("POST", "/api/auth/signup", json={
        "email": "location-test@example.org", "password": "Only-a-test-123", "profile": profile})
    assert response.status_code == 201
    token = response.json()["access_token"]

    def browse(path="", **params):
        result = api.request("GET", "/api/restaurants" + path, params=params, token=token)
        assert result.status_code == 200
        return result.json()

    full = browse(sort="distance", limit=20)
    rows = full["restaurants"]
    keys = [(r["example_dish"]["distance_km"], r["restaurant"]["id"]) for r in rows]
    assert keys == sorted(keys) and keys[0] == (0, "R077")
    assert len(rows) == full["total_matches"] > 12
    assert browse(sort="distance", offset=9, limit=3)["restaurants"] == rows[9:12]
    assert browse("/R077/menu")["distance_km"] == 0
    empty = browse("/R077/menu", query="xyz-none")
    assert empty["distance_km"] == 0 and empty["eta_minutes"] is None
    profile.update(lat=18.5204, lng=73.8567)
    changed = api.request("PUT", "/api/profile", token=token, json=profile)
    assert changed.status_code == 200
    after = browse("/R077/menu")
    assert 5 < after["distance_km"] < 6
    assert all(d["distance_km"] == after["distance_km"] for d in after["dishes"])
    assert after["eta_minutes"] == min(d["eta_minutes"] for d in after["dishes"])
    assert browse(query="Green Cafe 77")["restaurants"][0]["example_dish"]["distance_km"] == after["distance_km"]
