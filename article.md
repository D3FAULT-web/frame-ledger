# When an empty iframe sandbox disappears

A preview component passes its screenshot test. The invoice still fits the panel, the toolbar still opens, and the page looks identical. Yet the new build dropped one attribute. How do you make that change visible to the engineer approving the release?

**AI disclosure.** OpenAI generated this article and the accompanying editorial illustration. The technical cover and terminal animation were rendered with Python. The examples use synthetic HTML, and this article is intended for free access.

[INSERT_COVER_IMAGE]

*Frame Ledger, a Python-rendered diagrammatic cover. The alternate glass architecture illustration is AI-generated with OpenAI.*

## A small distinction with a large effect on the diff

Consider the difference between these two exports.

```html
<iframe data-slot="invoice" sandbox></iframe>
<iframe data-slot="invoice"></iframe>
```

The first element declares a sandbox with no exceptions. The second declares no sandbox on the element. A comparison that reads the attribute and substitutes an empty string for a missing value would give both lines the same result.

The [HTML standard](https://html.spec.whatwg.org/multipage/iframe-embed-object.html#attr-iframe-sandbox) defines the sandbox attribute and its tokens. [MDN’s iframe reference](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe) describes the individual exceptions. Neither line above tells us the complete policy applied to a real document. An ancestor or a response header may impose its own restrictions.

Frame Ledger answers a narrower release question. Which embedded components gained declared exceptions, lost their sandbox, or appeared for the first time?

## Match components before comparing permissions

A positional diff breaks when a designer moves a help panel above an invoice preview. A URL can be equally misleading if the application signs a new link for each session. Frame Ledger uses the pair of a page key and a stable data-slot value. The component owner assigns these identifiers in a build export. The scanner never follows a link.

Each record in a UTF-8 JSON Lines file contains two snapshots. Here is a complete record for a synthetic preview.

```json
{"page":"billing","before":"<iframe data-slot='invoice' sandbox></iframe>","after":"<iframe data-slot='invoice' sandbox='allow-forms'></iframe>"}
```

The parser builds two HTML5 trees and walks them iteratively. It skips template contents. It rejects duplicate slot names, repeated JSON keys, duplicate HTML attributes and unrecognized sandbox tokens. If one page is ambiguous, the entire batch fails. That choice costs availability when one exporter misbehaves, but it keeps an incomplete report from looking like a clean release.

The comparison preserves three possibilities for each side. A frame can be missing, present without a sandbox, or present with a set of declared exceptions. The JSON report uses a state label to distinguish missing frames from absent attributes. An empty array always represents a present sandbox with no grants.

## Why counting tokens fails

Suppose the baseline grants forms and the candidate grants scripts. Both sets contain one token. A count shows no difference. Subtracting the old set from the new one exposes the addition. Frame Ledger calls the result expanded even if another token disappeared. The label means at least one token was added. It makes no claim about the relative power of two different capabilities.

A new, tightly sandboxed frame also enters the review queue. Its owner has yet to establish a baseline. An existing frame without a sandbox stays in the queue on later runs. This is a conservative policy. Teams that accept long-lived exceptions should plan for repeat reviews before making the gate mandatory.

## Reproduce the four decisions

The repository is https://github.com/D3FAULT-web/frame-ledger.

Create and activate a Python 3.12 virtual environment, then run the following commands from the repository root.

```sh
python -m pip install -r requirements.txt
python cli.py scan --simulate
python cli.py scan --file sample.jsonl --json
python -m pytest -q
```

[INSERT_CLI_DEMO.gif]

*Python-rendered replay of the CLI using the built-in synthetic pairs.*

The first page adds the forms exception. The second loses its sandbox. Both need review. The third removes the forms exception while preserving the sandbox. The fourth changes only the spelling case of the scripts token. Four pages produce four slot decisions and two reviews. This is a reproducible example of the decision rules. It gives no estimate of detection accuracy in production.

For a build export, replace sample.jsonl with your own sanitized file. Add `--gate` for an exit status of 1 when a review is needed. Treat exit status 2 as an input or invocation problem. The JSON includes a digest of the original input, so even changing line endings affects the digest. Compare the structured decisions when checking whether two differently formatted exports mean the same thing.

## Concurrency has a cost

The service validates a bounded batch before starting work. Up to four workers each take a page pair, parse it in a thread and write the result into the original position. A slow first page can finish last without changing the output order. The CLI permits one to eight workers. Running with one worker provides a useful reproducibility check.

Python threads keep parsing work away from the event loop, but CPU-heavy Python parsing still competes for interpreter time. More workers can increase memory pressure. The service admits two concurrent batches per process and returns 429 when both slots are occupied. A ten-second deadline limits upload time. It cannot stop a parser thread that is already running. For hostile inputs, a separate disposable worker with an enforced CPU budget would be appropriate. This version is designed for trusted, sanitized exports.

## Review a batch locally

With Docker Compose installed, run the following from the project directory.

```sh
docker compose up -d
docker compose ps
```

Open http://127.0.0.1:8000 and choose **Run simulation**. Select **Only reviews**, then expand the second entry. Look for a previously present scripts exception followed by an absent sandbox. Choose **Export JSON** to keep the evidence. **Choose JSONL** accepts a local batch. HTMX refreshes the activity counters every two seconds. The chart counts decisions by state.

The container runs as a non-root user with a read-only filesystem. The host port binds to loopback. The dashboard uses third-party CDN scripts that can access the page, including the file selector. Use the CLI for sensitive exports. Stop the service with `docker compose down`.

## What a green result leaves open

An export taken before the preview mounts may contain no iframe at all. If both exports miss it, the scanner returns zero slots. Check the expected component inventory and compare captures taken at the same application milestone. A zero-review report is only useful when the export includes the components you meant to review.

A practical first rollout is to select one page with a known preview, record its expected slot, and run the comparison alongside screenshot tests. When a review appears, ask the component owner which user interaction needs the added permission. That question is much easier to answer while the change is still in the release diff.
