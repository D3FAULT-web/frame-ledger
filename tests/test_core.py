import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from app import app
from cli import cli
from engine import MAX_BYTES, Invalid, audit, compare, simulate, snapshot

ROOT = Path(__file__).resolve().parents[1]
FRAME = '<iframe data-slot="a" sandbox></iframe>'
client = TestClient(app)
runner = CliRunner()


def test_replay():
    raw = (ROOT / "sample.jsonl").read_bytes()
    assert simulate() == raw
    result = asyncio.run(audit(raw, 1))
    assert result == asyncio.run(audit(raw, 8))
    assert result["counts"] == dict(expanded=1, unrestricted=1, reduced=1, stable=1)
    assert result["reviews"] == 2


@pytest.mark.parametrize(
    "raw",
    [
        b"",
        b"{}",
        b"\xff",
        b"[]",
        b"x" * (MAX_BYTES + 1),
        simulate() * 2,
        b'{"page":"p","page":"p","before":"x","after":"y"}',
    ],
    ids=["empty", "fields", "encoding", "array", "size", "pages", "keys"],
)
def test_reject(raw):
    with pytest.raises(Invalid):
        asyncio.run(audit(raw))


@pytest.mark.parametrize(
    "html",
    [
        FRAME * 2,
        "<iframe>",
        FRAME.replace("sandbox", "sandbox sandbox"),
        FRAME.replace("sandbox", "sandbox=unknown"),
        "<" * 1501,
    ],
)
def test_ambiguous(html):
    with pytest.raises(Invalid):
        snapshot(html)


def test_templates_and_entities():
    assert snapshot("<template>" + FRAME + "</template>") == {}
    assert snapshot(
        FRAME.replace("sandbox", 'sandbox="ALLOW-FORMS&#9;allow-forms"')
    ) == {"a": {"allow-forms"}}


@pytest.mark.parametrize(
    "left,right,state",
    [
        ("<p>", FRAME, "introduced"),
        (FRAME, "<p>", "removed"),
        (FRAME.replace("sandbox", ""), FRAME, "sandbox_added"),
        (
            FRAME.replace("sandbox", ""),
            FRAME.replace("sandbox", ""),
            "existing_unrestricted",
        ),
        (
            FRAME.replace("sandbox", "sandbox=allow-forms"),
            FRAME.replace("sandbox", "sandbox=allow-scripts"),
            "expanded",
        ),
    ],
)
def test_transitions(left, right, state):
    assert (
        compare(dict(page="p", before=left, after=right))["slots"][0]["state"] == state
    )


def test_cli():
    run = runner.invoke(cli, ["scan", "--simulate", "--json", "--gate"])
    assert run.exit_code == 1 and json.loads(run.stdout)["reviews"] == 2
    assert runner.invoke(cli, ["scan"]).exit_code == 2
    assert (
        runner.invoke(cli, ["scan", "--file", str(ROOT / "sample.jsonl")]).exit_code
        == 0
    )


def test_dashboard():
    html = client.get("/")
    assert (
        html.status_code == 200
        and 'hx-get="/activity"' in html.text
        and "new Chart" in html.text
    )
    assert client.get("/health").json()["ready"]
    assert "completed" in client.get("/activity").text
    data = client.post(
        "/scan", content=simulate(), headers={"Content-Type": "application/x-ndjson"}
    )
    assert (
        data.status_code == 200
        and data.json() == client.post("/scan?simulate_mode=true").json()
    )
    assert "<iframe" not in data.text and data.headers["cache-control"] == "no-store"


def test_limits():
    assert client.post("/scan", content=b"x" * (MAX_BYTES + 1)).status_code == 413
    assert client.post("/scan", content=b"a").status_code == 415
    assert client.post("/scan?simulate_mode=true", content=b"x").status_code == 400
    assert (
        client.post("/scan", headers={"Origin": "https://example.invalid"}).status_code
        == 403
    )
    assert (
        client.post(
            "/scan", content=b"{", headers={"Content-Type": "application/x-ndjson"}
        ).status_code
        == 422
    )
