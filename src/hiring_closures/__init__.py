"""Read the hiring-closures dataset: daily counts of job postings that appeared on, and
stopped appearing on, public ATS boards.

The free sample is a six-column company-day table published under CC0. A paid archive is
the same six columns without the rolling window, plus job-level event files. Everything
here is pure over already-loaded rows except :func:`load` and :func:`load_events`, so the
analysis functions work offline and in tests.

A `removed` count is an observation, not an outcome: a posting that answered on one day
did not answer on a later one. See the README for what that does and does not mean.
"""

from __future__ import annotations

import csv
import gzip
import io
import json
from collections.abc import Iterable
from dataclasses import asdict, dataclass, is_dataclass
from pathlib import Path
from typing import Any

import httpx

from .freshness import DayCoverage, Freshness, freshness

__version__ = "0.1.2"

__all__ = [
    "FREE_SAMPLE_URL",
    "COLUMNS",
    "Closure",
    "Summary",
    "DayCoverage",
    "Freshness",
    "freshness",
    "load",
    "load_events",
    "parse",
    "recent_closures",
    "company_summary",
    "to_dataframe",
]

#: The last three available observation days, scheduled for daily publication. Check
#: freshness explicitly: missing days can make the window longer than 72 clock hours.
FREE_SAMPLE_URL = (
    "https://raw.githubusercontent.com/moonie0201/hiring-closures/main/data/sample/closures-72h.csv"
)

COLUMNS = ("d", "provider", "company", "open", "added", "removed")


@dataclass(frozen=True, slots=True)
class Closure:
    """One company, one observation day."""

    d: str
    """Observation date, ``YYYY-MM-DD``. Our clock, not the provider's."""
    provider: str
    company: str
    open: int
    """Postings the board returned that day."""
    added: int | None
    """Postings first seen that day. ``None`` on a board's first measured day: every
    posting is new to the dataset then, which is a baseline, not hiring."""
    removed: int
    """Postings the board stopped returning that day."""


@dataclass(frozen=True, slots=True)
class Summary:
    """One company over a window of :class:`Closure` rows."""

    provider: str
    company: str
    days: int
    first_day: str
    last_day: str
    open_latest: int
    added: int
    removed: int
    net: int
    """``added - removed``. Positive means the board grew over the window."""
    closure_rate: float
    """``removed / (open on the first day + added after it)`` — the share of postings
    observed in the window that stopped being returned. Approximate when days are
    missing from the window."""


# --- loading -----------------------------------------------------------------


def _fetch(
    source: str | Path,
    headers: dict[str, str] | None,
    timeout: float,
    client: httpx.Client | None,
) -> bytes:
    """URL or local path. Buyers get a delivered file; the free sample is a URL."""
    text = str(source)
    if not text.startswith(("http://", "https://")):
        return Path(text).expanduser().read_bytes()
    if client is not None:
        response = client.get(text, headers=headers)
    else:
        with httpx.Client(follow_redirects=True, timeout=timeout) as owned:
            response = owned.get(text, headers=headers)
    response.raise_for_status()
    return response.content


def _text(blob: bytes) -> str:
    """Gzip is detected by magic bytes, so `.csv` and `.csv.gz` are the same call."""
    if blob[:2] == b"\x1f\x8b":
        blob = gzip.decompress(blob)
    return blob.decode("utf-8-sig")


def parse(text: str, *, strict: bool = False) -> list[Closure]:
    """Parse the six-column closure CSV. Raises :class:`ValueError` if it is not one.

    ``strict=True`` raises on a row whose ``open``/``added``/``removed`` fields fail the
    existing numeric conversion (or are truncated at the physical end of the file) instead
    of skipping that line. It also rejects empty or duplicate header names, comparing
    names after trimming whitespace, removing a leading BOM, trimming again and casefolding.
    This comparison does not rename columns; required names still match exactly. No other
    schema, date, or count validation is added. Non-strict parsing keeps the last value
    for an exactly duplicated name and ignores extra columns.
    """
    reader = csv.DictReader(io.StringIO(text.removeprefix("\ufeff")))
    if strict:
        seen = set()
        for position, name in enumerate(reader.fieldnames or (), start=1):
            normalized = name.strip().removeprefix("\ufeff").strip().casefold()
            if not normalized:
                raise ValueError(f"invalid closures header: empty column at position {position}")
            if normalized in seen:
                raise ValueError(
                    f"invalid closures header: duplicate column at position {position}"
                )
            seen.add(normalized)
    missing = set(COLUMNS) - set(reader.fieldnames or ())
    if missing:
        raise ValueError(f"not a closures file: missing column(s) {sorted(missing)}")
    rows = []
    for row in reader:
        try:
            rows.append(
                Closure(
                    d=(row["d"] or "").strip(),
                    provider=(row["provider"] or "").strip(),
                    company=(row["company"] or "").strip(),
                    open=int(row["open"]),
                    added=int(row["added"]) if str(row["added"]).strip() else None,
                    removed=int(row["removed"]),
                )
            )
        except (TypeError, ValueError):
            if strict:
                raise ValueError(f"invalid closures record at line {reader.line_num}") from None
            continue  # a truncated or malformed line costs that line, not the file
    rows.sort(key=lambda r: (r.d, r.provider, r.company))
    return rows


def load(
    source: str | Path = FREE_SAMPLE_URL,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 30.0,
    client: httpx.Client | None = None,
    strict: bool = False,
) -> list[Closure]:
    """Load closure rows from a URL or a local file.

    ``load()`` reads the free public sample. A paid archive is the same six columns with
    no rolling window: ``load("https://.../archive.csv.gz", headers={"Authorization": ...})``
    or ``load("~/archive.csv.gz")`` for a delivered file. Pass ``client`` to reuse a
    configured :class:`httpx.Client` (proxy, retries, auth).

    ``strict`` is forwarded to :func:`parse`: it rejects empty or duplicate headers and
    raises on a row whose numeric fields fail the existing conversion (or are truncated
    at the physical end of the file) instead of skipping that line. See :func:`parse` for
    header comparison rules; no other schema, date, or count validation is added.
    """
    return parse(_text(_fetch(source, headers, timeout, client)), strict=strict)


def load_events(
    source: str | Path,
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 30.0,
    client: httpx.Client | None = None,
    strict: bool = False,
) -> list[dict[str, Any]]:
    """Load a paid job-level event file (JSONL). Parsed, not analysed — the rows are
    dicts with the documented event keys. There is no free source for this.

    With ``strict=True``, malformed JSON or non-object rows raise ValueError with
    the physical line number instead of silently losing delivered records.
    Event schema and commercial rights are not validated by this option.
    """
    rows = []
    # JSONL framing is LF, not Unicode line boundaries: str.splitlines() also splits on
    # separators like U+2028 that are valid JSON string content, corrupting those records.
    for number, line in enumerate(_text(_fetch(source, headers, timeout, client)).split("\n"), 1):
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            if strict:
                raise ValueError(f"invalid event record at line {number}") from None
            continue
        if isinstance(row, dict):
            rows.append(row)
        elif strict:
            raise ValueError(f"event record at line {number} must be an object")
    return rows


# --- analysis ----------------------------------------------------------------


def recent_closures(
    rows: Iterable[Closure],
    *,
    days: int = 7,
    provider: str | None = None,
    company: str | None = None,
    min_removed: int = 1,
) -> list[Closure]:
    """The last `days` observation days that are actually in `rows`, newest first.

    Counted from the newest day present, not from today: the published file lags the
    observation by a day, so a wall-clock window would silently drop the newest data.
    """
    rows = list(rows)
    if not rows:
        return []
    cutoff = sorted({r.d for r in rows})[-max(days, 1) :][0]
    hits = [
        r
        for r in rows
        if r.d >= cutoff
        and r.removed >= min_removed
        and (provider is None or r.provider == provider)
        and (company is None or r.company == company)
    ]
    hits.sort(key=lambda r: (r.d, r.removed), reverse=True)
    return hits


def company_summary(rows: Iterable[Closure]) -> list[Summary]:
    """Aggregate closure rows per company, most removals first."""
    grouped: dict[tuple[str, str], list[Closure]] = {}
    for row in rows:
        grouped.setdefault((row.provider, row.company), []).append(row)

    out = []
    for (provider, company), group in grouped.items():
        group.sort(key=lambda r: r.d)
        added = sum(r.added or 0 for r in group)
        removed = sum(r.removed for r in group)
        # The first day's `open` already contains that day's `added` (published as null),
        # so only later days contribute new postings to the denominator.
        exposed = group[0].open + sum(r.added or 0 for r in group[1:])
        out.append(
            Summary(
                provider=provider,
                company=company,
                days=len(group),
                first_day=group[0].d,
                last_day=group[-1].d,
                open_latest=group[-1].open,
                added=added,
                removed=removed,
                net=added - removed,
                closure_rate=round(removed / exposed, 4) if exposed else 0.0,
            )
        )
    out.sort(key=lambda s: (-s.removed, s.provider, s.company))
    return out


def to_dataframe(rows: Iterable[Any]) -> Any:
    """Closures, summaries or event dicts -> a pandas DataFrame.

    pandas is optional. Without it this raises an :class:`ImportError` naming the extra;
    every other function in this package works without it.
    """
    try:
        import pandas as pd
    except ImportError as exc:
        raise ImportError(
            "to_dataframe() needs pandas: pip install 'hiring-closures[pandas]'"
        ) from exc
    return pd.DataFrame([asdict(r) if is_dataclass(r) else dict(r) for r in rows])
