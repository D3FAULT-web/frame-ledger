"""Offline comparison of declared iframe sandbox grants."""

import asyncio
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

import html5lib

MAX_BYTES = 1_048_576
MAX_DOC = 65_536
NAME = re.compile(r"[A-Za-z0-9_-]{1,48}")
HTML = "{http://www.w3.org/1999/xhtml}"
TOKENS = frozenset(
    (
        "allow-downloads allow-forms allow-modals allow-orientation-lock "
        "allow-pointer-lock allow-popups allow-popups-to-escape-sandbox "
        "allow-presentation allow-same-origin allow-scripts "
        "allow-storage-access-by-user-activation allow-top-navigation "
        "allow-top-navigation-by-user-activation allow-top-navigation-to-custom-protocols"
    ).split()
)


class Invalid(ValueError):
    """The batch cannot be compared reliably."""


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise Invalid("Duplicate JSON key")
    return obj


def read_batch(raw: bytes):
    if not 0 < len(raw) <= MAX_BYTES:
        raise Invalid("Expected 1 byte to 1 MiB")
    try:
        rows = [
            json.loads(line, object_pairs_hook=unique)
            for line in raw.decode("utf-8").split("\n")
            if line.strip()
        ]
        if not 1 <= len(rows) <= 128:
            raise Invalid("Expected 1 to 128 comparison pairs")
        seen = set()
        for row in rows:
            if type(row) is not dict or set(row) != {"page", "before", "after"}:
                raise Invalid("Expected page, before and after")
            if not all(
                type(v) is str and 0 < len(v.encode()) <= MAX_DOC for v in row.values()
            ):
                raise Invalid("Expected nonempty UTF-8 strings up to 64 KiB")
            if not NAME.fullmatch(row["page"]) or row["page"] in seen:
                raise Invalid("Invalid or duplicate page key")
            seen.add(row["page"])
        return rows
    except (UnicodeError, RecursionError, json.JSONDecodeError, OverflowError) as exc:
        raise Invalid("Malformed UTF-8 JSON Lines") from exc


def snapshot(source):
    if source.count("<") > 1500 or "\x00" in source or not source.strip():
        raise Invalid("Invalid or oversized markup")
    parser = html5lib.HTMLParser()
    root = parser.parse(source, scripting=True)
    if any(code == "duplicate-attribute" for _, code, _ in parser.errors):
        raise Invalid("Duplicate HTML attribute")
    frames = {}
    stack = [root]
    while stack:
        node = stack.pop()
        if node.tag == HTML + "template":
            continue
        stack.extend(reversed(list(node)))
        if node.tag != HTML + "iframe":
            continue
        key = node.get("data-slot", "")
        if not NAME.fullmatch(key) or key in frames or len(frames) >= 128:
            raise Invalid("Expected up to 128 uniquely labeled frames per document")
        value = node.get("sandbox")
        grants = None
        if value is not None:
            grants = frozenset(re.findall(r"[^ \t\n\r\f]+", value.lower()))
            if grants - TOKENS:
                raise Invalid("Unrecognized sandbox token")
        frames[key] = grants
    return frames


def compare(row):
    a, b = (snapshot(row[k]) for k in ("before", "after"))
    changes = []
    for key in sorted(a.keys() | b.keys()):
        old, new = a.get(key), b.get(key)
        if key not in b:
            kind = "removed"
        elif new is None:
            kind = (
                "unrestricted"
                if key not in a or old is not None
                else "existing_unrestricted"
            )
        elif key not in a:
            kind = "introduced"
        elif old is None:
            kind = "sandbox_added"
        elif new - old:
            kind = "expanded"
        elif old - new:
            kind = "reduced"
        else:
            kind = "stable"
        changes.append(
            dict(
                slot=key,
                state=kind,
                before=sorted(old) if old is not None else None,
                after=sorted(new) if new is not None else None,
                review=kind
                in {"expanded", "unrestricted", "existing_unrestricted", "introduced"},
            )
        )
    return dict(page=row["page"], slots=changes)


async def audit(raw, workers=4, tick=None):
    if not 1 <= workers <= 8:
        raise Invalid("Use 1 to 8 workers")
    rows = read_batch(raw)
    pending = iter(enumerate(rows))
    result = [None] * len(rows)

    async def worker():
        for i, row in pending:
            result[i] = await asyncio.to_thread(compare, row)
            if tick:
                tick(len(rows))

    outcomes = await asyncio.gather(
        *(worker() for _ in range(min(workers, len(rows)))), return_exceptions=True
    )
    for outcome in outcomes:
        if isinstance(outcome, BaseException):
            raise outcome
    slots = [s for page in result for s in page["slots"]]
    return dict(
        schema=1,
        digest=sha256(raw).hexdigest(),
        pages=len(rows),
        slots=len(slots),
        reviews=sum(s["review"] for s in slots),
        counts=dict(sorted(Counter(s["state"] for s in slots).items())),
        results=result,
    )


def simulate():
    cases = [
        ("", "allow-forms"),
        ("allow-scripts", None),
        ("allow-forms", ""),
        ("allow-scripts", "ALLOW-SCRIPTS"),
    ]

    def frame(tokens):
        attr = "" if tokens is None else f' sandbox="{tokens}"'
        return f'<iframe data-slot="preview"{attr}></iframe>'

    return (
        "\n".join(
            json.dumps(dict(page=f"page-{i}", before=frame(a), after=frame(b)))
            for i, (a, b) in enumerate(cases, 1)
        )
        + "\n"
    ).encode()


def load(path: Path):
    if not path.is_file():
        raise Invalid("Expected a regular file")
    with path.open("rb") as stream:
        return stream.read(MAX_BYTES + 1)
