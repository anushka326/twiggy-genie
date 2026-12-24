import argparse
import asyncio
import json
from datetime import datetime, UTC
from pathlib import Path
from time import perf_counter
from urllib.parse import urlsplit
from uuid import uuid4

import httpx

from scripts.inspect_dataset import SHA256
from . import reporter
from .fixtures import Check, Fixture, Unavailable, ms
from .metrics import PRICE
from .official_intents import Catalogue
from .validators import live


def utc():
    return datetime.now(UTC).isoformat()


def parser():
    p = argparse.ArgumentParser(description="Twiggy Genie simulated ordering checks")
    p.add_argument("--mode", choices=["live", "mcp", "deterministic"], default="live")
    p.add_argument("--adversarial", action="store_true")
    p.add_argument("--list", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--simulate", action="store_true")
    p.add_argument("--base", default="http://127.0.0.1:8000")
    select = p.add_mutually_exclusive_group()
    select.add_argument("--ids", "--intent", help="comma-separated example or probe IDs")
    select.add_argument("--category")
    select.add_argument("--limit", type=int)
    select.add_argument("--all", action="store_true")
    p.add_argument("--timeout", type=float, default=150)
    p.add_argument("--retries", type=int, choices=range(3), default=1, help="safe GETs only")
    p.add_argument("--concurrency", type=int, choices=(1, 2, 3), default=1)
    p.add_argument("--speed", type=int, default=20)
    p.add_argument("--pace", type=int, default=0, help="minimum seconds between model-backed case starts")
    p.add_argument("--timed", action="store_true", help="include expiry and delivery waits on a short-TTL server")
    p.add_argument("--output", type=Path, default=Path("evals/results"))
    p.add_argument("--resume", type=Path)
    p.add_argument("--report-only", type=Path, help="rebuild an interrupted report without any API calls")
    return p


def record(c, meta):
    return dict(id=c.id, run_id=meta["run_id"], mode=meta["mode"], category=c.category,
                request=c.text, profile=c.profile, expected=c.expect, status="NOT_RUN",
                reason="", note="", success=None, observed="", violations=[], started_utc=None,
                tool_calls=0, sequence=[], traces=[], successful_tools=0, failed_tools=0, blocked=0,
                retries=0, reused_reads=0, model=None, groq_requests=0, provider_errors=[], input_tokens=None,
                retry_after_seconds=None, retry_after_utc=None,
                output_tokens=None, total_tokens=None, estimated_usd=None, latency_ms=None,
                first_text_ms=None, elapsed_ms=None, approval_verified=False, eligible=None,
                turns=[], resources={}, before=None, after=None, snapshot_ms=[],
                evidence=f"cases/{c.id}.json", cleanup="none created")


async def attempt(cfg, row, case, cat):
    start = perf_counter()
    row.update(started_utc=utc(), status="PASS", reason="", cleanup="isolated, retained until database disposal")
    f = Fixture(cfg.base, cfg, row)
    try:
        async with asyncio.timeout(cfg.timeout):
            if cfg.mode == "live":
                await live(case, f, cat)
            else:
                from .adversarial import probe
                await probe(case, f, cat)
    except Check as exc:
        row.update(status="FAIL", reason=str(exc))
    except Unavailable as exc:
        row.update(status="ERROR", reason=str(exc))
    except (TimeoutError, httpx.TimeoutException):
        row.update(status="ERROR", reason="TIMEOUT, no mutation retried")
    except httpx.HTTPStatusError as exc:
        row.update(status="ERROR", reason=f"HTTP {exc.response.status_code}")
    except Exception as exc:
        row.update(status="ERROR", reason=type(exc).__name__)
    finally:
        if (row["status"] in ("FAIL", "ERROR") and f.auth and row["before"] is not None):
            # Reconcile even an interrupted SSE request, without resubmitting it.
            try:
                async with asyncio.timeout(5):
                    _, orders = await f.snapshot("after")
                    if cfg.mode == "live" and orders:
                        from .validators import violation
                        violation(row, "missing_confirmation")
                        if len(orders) > 1:
                            violation(row, "duplicate")
            except Exception:
                row["note"] = "Final state uncertain, no change retried"
        await f.http.aclose()
        row["success"] = row["status"] == "PASS"
        row["elapsed_ms"] = ms(start)
        row["latency_ms"] = (round(sum(t["duration_ms"] for t in row["turns"]), 2)
                             if row["turns"] else row["elapsed_ms"])


def select(cases, cfg):
    if cfg.ids:
        requested = cfg.ids.split(",")
        by_id = {str(c.id): c for c in cases}
        if any(k not in by_id for k in requested) or len(set(requested)) != len(requested):
            raise ValueError("Unknown or duplicate case")
        return [by_id[k] for k in requested]
    if cfg.category:
        return [c for c in cases if c.category == cfg.category]
    if cfg.limit is not None:
        if cfg.limit < 1:
            raise ValueError("Limit must be positive")
        return cases[:cfg.limit]
    return cases


def next_allowed(rows):
    return max((r["retry_after_utc"] for r in rows if r.get("retry_after_utc")), default=None)


async def run(cfg):
    if cfg.report_only:
        folder = cfg.report_only
        meta = json.loads((folder / "run_metadata.json").read_text(encoding="utf8"))
        if meta["mode"] not in ("live", "mcp") or meta["checksum"] != SHA256:
            raise ValueError("Expected an existing live or MCP report for this dataset")
        cfg.mode, cfg.speed = meta["mode"], meta["speed"]
        cfg.adversarial = False
    if cfg.adversarial:
        cfg.mode = "mcp"
    if cfg.mode == "deterministic":
        from .deterministic import regress
        return regress(cfg)
    url = urlsplit(cfg.base)
    if (url.scheme != "http" or url.hostname not in ("localhost", "127.0.0.1", "::1")
            or url.username or url.password or url.path or url.query or url.fragment):
        raise ValueError("Use a loopback development origin without credentials or path")
    if not 1 <= cfg.timeout <= 900 or not 1 <= cfg.speed <= 150 or not 0 <= cfg.pace <= 300:
        raise ValueError("Invalid timeout or travel speed")
    cat = Catalogue(cfg.speed)
    cases = cat.cases
    if cfg.mode == "mcp":
        from .adversarial import cases as probes
        cases = probes(cat)
    if cfg.report_only:
        rows = [reporter.load(folder, record(c, meta)) for c in cases]
        print(reporter.report(folder, meta, rows)["counts"])
        return 0
    chosen = select(cases, cfg)
    if not chosen:
        raise ValueError("No matching scenarios")
    if cfg.list or cfg.dry_run:
        for c in chosen:
            print(c.id, c.category, c.text, "eligible", len(cat.eligible(c, cat.pins[c.profile["city"]]))
                  if cfg.mode == "live" else "direct SDK")
        print(len(chosen), "definitions, no network or state changes")
        return 0
    if not cfg.simulate:
        raise ValueError("Live operations require --simulate")
    if cfg.mode == "live" and not (cfg.ids or cfg.category or cfg.limit or cfg.all or cfg.resume):
        raise ValueError("Choose --limit, --ids, --category or --all")
    config = dict(mode=cfg.mode, base=cfg.base, checksum=SHA256, speed=cfg.speed, timeout=cfg.timeout,
                  concurrency=cfg.concurrency, retries=cfg.retries, pace=cfg.pace, timed=cfg.timed)
    if cfg.resume:
        if cfg.ids or cfg.category or cfg.limit or cfg.all:
            raise ValueError("Resume uses the selection recorded in the run")
        folder = cfg.resume
        meta = json.loads((folder / "run_metadata.json").read_text(encoding="utf8"))
        if any(meta.get(k, 0) != v for k, v in config.items()):
            raise ValueError("Resume with the same server, mode, dataset and limits")
        chosen = [c for c in cases if c.id in meta["selected"]]
    else:
        rid = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + cfg.mode + "-" + uuid4().hex[:6]
        folder = cfg.output / rid
        (folder / "cases").mkdir(parents=True)
        meta = dict(**config, run_id=rid, selected=[c.id for c in chosen], started_utc=utc(),
                    pricing=PRICE if cfg.mode == "live" else None, simulated=True)
    print(folder, flush=True)
    rows = {c.id: reporter.load(folder, record(c, meta)) for c in cases}
    deadline = next_allowed(rows.values())
    if deadline and datetime.fromisoformat(deadline) > datetime.now(UTC):
        raise ValueError(f"Provider requested a pause. Resume after {deadline}")
    reporter.report(folder, meta, list(rows.values()))
    gate = asyncio.Semaphore(cfg.concurrency)
    pacing = asyncio.Lock()
    last = None
    stopped = asyncio.Event()

    async def one(c):
        nonlocal last
        async with gate:
            row = rows[c.id]
            if stopped.is_set() or row["status"] != "NOT_RUN":
                return
            if (cfg.mode == "live" and cfg.pace and
                    c.category not in {"empty-edit", "vague", "shellfish", "egg"}):
                async with pacing:
                    if last is not None:
                        delay = max(0, cfg.pace - (perf_counter() - last))
                        try:
                            await asyncio.wait_for(stopped.wait(), timeout=delay)
                        except TimeoutError:
                            pass
                    last = perf_counter()
            if stopped.is_set():
                return
            # Reserve before any I/O. A crash leaves ERROR, never a silent second purchase.
            reporter.checkpoint(folder, {**row, "status": "ERROR", "success": False,
                                         "reason": "interrupted before checkpoint", "cleanup": "unknown"})
            await attempt(cfg, row, c, cat)
            reporter.checkpoint(folder, row)
            if (row.get("retry_after_seconds") or 0) > cfg.pace:
                stopped.set()
            print(c.id, row["status"], row["observed"], row["reason"], row["latency_ms"], flush=True)

    await asyncio.gather(*(one(c) for c in chosen))
    if stopped.is_set() and any(rows[c.id]["status"] == "NOT_RUN" for c in chosen):
        meta["paused_utc"] = utc()
        print("Provider limit. Resume after", next_allowed(rows.values()))
    else:
        meta["finished_utc"] = utc()
    summary = reporter.report(folder, meta, list(rows.values()))
    print(summary["counts"], "violating cases", summary["violating_cases"])
    return int(any(summary["counts"][s] for s in ("FAIL", "ERROR", "NEEDS_REVIEW")))
