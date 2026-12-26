"""Check the saved assets and replay, optionally against the loopback service."""

import json
import subprocess
import sys
from pathlib import Path

import httpx
from PIL import Image

root = Path(__file__).parent
raw = subprocess.check_output(
    [sys.executable, "cli.py", "scan", "--simulate", "--json"], cwd=root
)
data = json.loads(raw)
assert data["counts"] == {"expanded": 1, "unrestricted": 1, "stable": 1, "reduced": 1}
assert (data["pages"], data["reviews"]) == (4, 2)
for name in ["cli_demo.gif", "cover_article.png", "editorial.png"]:
    with Image.open(root / name) as img:
        if name.endswith(".gif"):
            assert img.n_frames >= 18
            img.seek(img.n_frames - 1)
        elif name.startswith("cover"):
            assert img.size == (1600, 900)
        else:
            assert abs(img.width / img.height - 16 / 9) < 0.01
        img.load()
if "--live" in sys.argv:
    with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False) as client:
        assert client.get("/health").json()["ready"]
        assert "Frame Ledger" in client.get("/").raise_for_status().text
        assert client.post("/scan?simulate_mode=true").raise_for_status().json() == data
        assert (
            client.post(
                "/scan",
                content=(root / "sample.jsonl").read_bytes(),
                headers={"Content-Type": "application/x-ndjson"},
            )
            .raise_for_status()
            .json()
            == data
        )
print("Replay and assets passed", "with loopback HTTP" if "--live" in sys.argv else "")
