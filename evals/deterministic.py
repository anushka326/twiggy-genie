"""Real isolated database tests with controlled model responses. Never included in M6."""
import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from xml.etree.ElementTree import parse

from sqlalchemy.engine import make_url

from .reporter import dump


def regress(cfg):
    if cfg.list or cfg.dry_run:
        print("Controlled provider, backend/tests, rollback PostgreSQL, no live requests")
        return 0
    if not os.environ.get("TEST_DATABASE_URL") or make_url(os.environ["TEST_DATABASE_URL"]).host not in (
            "localhost", "127.0.0.1", "::1"):
        raise ValueError("Provide an isolated loopback TEST_DATABASE_URL")
    rid = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ-deterministic")
    folder = cfg.output / rid
    folder.mkdir(parents=True)
    print(folder, flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        xml = Path(tmp) / "results.xml"
        result = subprocess.run([sys.executable, "-m", "pytest", "backend/tests", "-q", "--tb=short",
                                 "-ra", "--junitxml", str(xml)], check=False)
        if xml.exists():
            cases = [{"test": c.get("name"), "status": next(
                (t.upper() for t in ("error", "failure", "skipped") if c.find(t) is not None), "PASS")}
                     for c in parse(xml).iter("testcase")]
            dump(folder / "summary.json", dict(mode="deterministic", run_id=rid, tests=cases,
                                               passed=sum(x["status"] == "PASS" for x in cases)))
    return result.returncode
