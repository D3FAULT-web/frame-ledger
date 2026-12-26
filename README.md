# Frame Ledger

[![CI](https://github.com/D3FAULT-web/frame-ledger/actions/workflows/ci.yml/badge.svg)](https://github.com/D3FAULT-web/frame-ledger/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-246386)
![License](https://img.shields.io/badge/license-MIT-127869)

Compare declared iframe sandbox grants in two locally exported HTML snapshots. Match by stable component ID, review new grants and distinguish an empty sandbox from a missing one. No browser, URL fetching, JavaScript execution or database is required by the engine.

![Terminal replay of four synthetic page pairs](cli_demo.gif)

## Quickstart

Use Python 3.12 in a virtual environment. Activate it with `source .venv/bin/activate` on Linux or `.venv\Scripts\Activate.ps1` in Windows PowerShell after running `python -m venv .venv`.

```sh
python -m pip install -r requirements.txt
python cli.py scan --simulate
python cli.py scan --file sample.jsonl --workers 4 --json
python -m pytest -q
python render_visuals.py
python verify.py
```

Start the local service with Docker Desktop in Linux container mode or Docker Engine with Compose v2.

```sh
docker compose up -d
docker compose ps
python verify.py --live
docker compose down
```

Open http://127.0.0.1:8000 while the service is up. The live verifier is optional and requires local Python dependencies. For a native server use `python -m uvicorn app:app --host 127.0.0.1 --port 8000`.

## Data contract

Use sanitized UTF-8 JSON Lines. Each line contains exactly one page pair with unique page ID. Add a stable, unique data-slot attribute to every active iframe in each capture. Use 1–48 ASCII letters, digits, underscores or hyphens for IDs. Treat IDs as public report data. The bundled examples are synthetic and MIT licensed.

```json
{"page":"invoice","before":"<iframe data-slot='pdf' sandbox></iframe>","after":"<iframe data-slot='pdf' sandbox='allow-forms'></iframe>"}
```

Use `python cli.py fixture` to print the sample. For a release check run `python cli.py scan --file sample.jsonl --gate --json`. Exit 0 means the command succeeded, 1 means the gate found a review, and 2 means invalid input or usage. The sample yields four slots and two reviews. Reports preserve input page order and sort slots and tokens. The digest covers the exact input bytes including whitespace.

| State | Interpretation | Review |
| --- | --- | --- |
| expanded | At least one new token, including swaps | Yes |
| unrestricted / existing_unrestricted | Sandbox attribute absent now / in both captures | Yes |
| introduced | New sandboxed frame | Yes |
| reduced / stable | Strict subset / equal token set | No |
| removed / sandbox_added | Frame gone / sandbox newly present | No |

A null grant list means missing frame or missing sandbox. Consult state to distinguish the two. An empty list means sandbox with no exceptions.

```mermaid
flowchart TD
  A[CLI file or fixture] --> C[Bounded JSONL validation]
  B[FastAPI stream] --> C
  C --> D[Async worker pool]
  D --> E[HTML5 tree per snapshot]
  E --> F[Join by page and slot]
  F --> G[Ordered report]
  G --> H[Rich or JSON gate]
  G --> I[Dashboard and export]
```

## API and boundaries

POST raw bytes to `/scan` with Content-Type `application/x-ndjson`, or an empty POST to `/scan?simulate_mode=true`. GET `/health` returns readiness. GET `/activity` reports per-process counters. The server keeps no batch history. Two scans can run per process, each with four worker threads. Excess requests receive 429. The upload deadline is ten seconds. Inputs are limited to 1 MiB, 128 pairs, 64 KiB and 1,500 less-than signs per document, and 128 frames per document. Unknown sandbox tokens, duplicate attributes and ambiguous IDs invalidate the batch.

Keep this single-user service on loopback. There is no login. The dashboard loads Tailwind, HTMX and Chart.js from jsDelivr. Those scripts share page privileges, so use the offline CLI for confidential work. Reports expose IDs, counts, grants and a batch digest. Never commit real captures. Use trusted build exports only. Size limits do not guarantee a parser CPU deadline.

The parser uses HTML5 error recovery in scripting mode and skips template contents. No shadow roots, child documents, response headers, navigation state, origins or runtime mutations are evaluated. A missing attribute means no sandbox declared on that element. Other controls may still apply. Zero frames can indicate incomplete capture. Verify coverage independently before using this gate.

## References

- [HTML Standard — iframe sandbox](https://html.spec.whatwg.org/multipage/iframe-embed-object.html#attr-iframe-sandbox)
- [MDN — iframe](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe)

See [the walkthrough](article.md) and [image notes](COVER.md). MIT licensed.
