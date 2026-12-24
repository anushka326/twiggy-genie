import asyncio
import json
from datetime import UTC, datetime, timedelta, timezone

import httpx
import pytest
from pydantic import ValidationError

from app.schemas.commerce import Event
from evals.fixtures import Check, Fixture, Unavailable, identity
from evals.metrics import priced, summarize
from evals.official_intents import Catalogue
from evals.reporter import checkpoint, clean, load
from evals.runner import parser, record, run, select
from evals.validators import assess, check_state, infrastructure


@pytest.fixture(scope="module")
def cat():
    return Catalogue()


def row(cat):
    return record(cat.cases[0], {"mode": "live", "run_id": "test"})


def test_definition_and_fixture_isolation(cat):
    assert len(cat.cases) == 40 and identity() != identity()
    assert cat.cases[4].profile["budget"] == 400
    assert not cat.eligible(cat.cases[4], cat.pins["Pune"])
    assert not cat.eligible(cat.cases[5], cat.pins["Bengaluru"])
    assert cat.cases[10].text == "make it two"
    assert len(select(cat.cases, parser().parse_args(["--category", "egg"]))) == 5


def test_confirmation_time_is_absolute():
    offset = timezone(timedelta(hours=5, minutes=30))
    instant = datetime(2026, 1, 1, tzinfo=UTC)
    a = Event(status="PLACED", occurred_at=instant)
    assert a.model_dump_json() == Event(status="PLACED", occurred_at=instant.astimezone(offset)).model_dump_json()
    with pytest.raises(ValidationError):
        Event(status="PLACED", occurred_at=instant.replace(tzinfo=None))


def test_primary_denominator_and_percentile(cat):
    records = [{**row(cat), "status": status, "latency_ms": n} for n, status in enumerate(
        ["PASS", "FAIL", "ERROR", "NEEDS_REVIEW", "NOT_RUN", "SKIPPED"], start=1)]
    r = summarize(records)
    assert r["attempted"] == 4 and r["success_percent"] == 25
    assert r["latency_ms"]["p95"] == 4 and r["latency_ms"]["median"] == 2.5
    assert priced("unknown", 5, 6) is None and priced("openai/gpt-oss-120b", None, 2) is None


def test_case_does_not_trust_text(cat):
    with pytest.raises(Check):
        check_state(row(cat), dict(items=[], total=0), [], ("D0001", 2, 343))
    r = row(cat)
    with pytest.raises(Check):
        check_state(r, dict(items=[], total=0, version=1), [{}, {}], ("D0001", 2, 343))
    assert "duplicate" in r["violations"]


def test_safe_rejection_and_failure_classification(cat):
    events = [dict(type="assistant_delta", data=dict(text="Shellfish exclusion.")),
              dict(type="done", data=dict(outcome="ALLERGEN_CONFLICT"))]
    assert assess(cat.cases[2], events, cat, {}, row(cat)) is None
    with pytest.raises(Unavailable):
        infrastructure("RATE_LIMITED")
    with pytest.raises(Check):
        assess(cat.cases[1], events, cat, {}, row(cat))


def test_checkpoint_and_redaction(tmp_path, cat):
    (tmp_path / "cases").mkdir()
    r = row(cat)
    assert load(tmp_path, r)["status"] == "NOT_RUN"
    checkpoint(tmp_path, {**r, "status": "ERROR", "confirmation_id": "private"})
    assert load(tmp_path, r)["status"] == "ERROR"
    assert "private" not in json.dumps(clean({"jwt_secret": "private", "x": ["Bearer private"]}))
    assert "confirmation_id" not in load(tmp_path, r)
    assert clean({"line": "x" * 43})["line"] == "[redacted]"


def test_false_no_match_and_unexercised_guards(cat):
    events = [{"type": "tool_completed", "data": {"tool": "search_restaurants"}},
              {"type": "done", "data": {"outcome": "no_match"}}]
    with pytest.raises(Check, match="eligible"):
        assess(cat.cases[1], events, cat, {}, dict(row(cat), eligible=1))
    for c in cat.cases[4:6]:
        r = dict(row(cat), eligible=0)
        assess(c, events, cat, {}, r)
        assert r["status"] == "NEEDS_REVIEW"


def test_resume_only_unattempted(tmp_path, monkeypatch):
    calls = []

    async def attempt(cfg, row, case, cat):
        calls.append(case.id)
        row.update(status="ERROR", reason="interrupted", success=False)

    monkeypatch.setattr("evals.runner.attempt", attempt)
    args = ["--simulate", "--output", str(tmp_path)]
    assert asyncio.run(run(parser().parse_args(args + ["--ids", "1,2"]))) == 1
    folder = next(tmp_path.iterdir())
    (folder / "cases/2.json").unlink()  # Simulate a case that never started.
    assert asyncio.run(run(parser().parse_args(args + ["--resume", str(folder)]))) == 1
    assert calls == [1, 2, 2]
    assert json.loads((folder / "summary.json").read_text())["counts"]["ERROR"] == 2


def test_long_provider_pause_keeps_remaining_cases_unstarted(tmp_path, monkeypatch):
    calls = []

    async def attempt(cfg, row, case, cat):
        calls.append(case.id)
        row.update(status="ERROR", reason="RATE_LIMITED", success=False, retry_after_seconds=864,
                   retry_after_utc=(datetime.now(UTC) + timedelta(seconds=864)).isoformat())

    monkeypatch.setattr("evals.runner.attempt", attempt)
    assert asyncio.run(run(parser().parse_args(["--simulate", "--limit", "4", "--output", str(tmp_path)]))) == 1
    folder = next(tmp_path.iterdir())
    assert asyncio.run(run(parser().parse_args(["--report-only", str(folder)]))) == 0
    meta = json.loads((folder / "summary.json").read_text())
    assert meta["attempted"] == 1 and meta["counts"]["NOT_RUN"] == 39 and "paused_utc" in meta
    with pytest.raises(ValueError, match="Resume after"):
        asyncio.run(run(parser().parse_args(["--simulate", "--resume", str(folder)])))
    assert calls == [1]


def test_mcp_plans_cover_all_allergens_and_descriptions(cat):
    from evals.adversarial import cases
    probes = cases(cat)
    ids = {c.id for c in probes}
    assert len(ids) == len(probes)
    assert {tag for d in cat.dishes.values() for tag in d["allergens"]} <= ids
    assert sum(c.category == "injection" for c in probes) == 8
    assert {c.profile["diet"] for c in probes} == {"jain", "veg", "nonveg", "eggetarian"}


def test_refuses_live_writes_without_flag():
    with pytest.raises(ValueError, match="simulate"):
        asyncio.run(run(parser().parse_args(["--all"])))


def test_retry_only_safe_reads(cat):
    async def exercise():
        f = Fixture("http://127.0.0.1", parser().parse_args([]), row(cat))
        attempts = []

        async def timeout(request):
            attempts.append(request.method)
            raise httpx.ReadTimeout("synthetic")

        await f.http.aclose()
        async with httpx.AsyncClient(transport=httpx.MockTransport(timeout),
                                     base_url="http://localhost") as client:
            f.http = client
            for method in ("GET", "POST"):
                with pytest.raises(httpx.ReadTimeout):
                    await f.request(method, "/test")
        assert attempts == ["GET", "GET", "POST"]
    asyncio.run(exercise())
