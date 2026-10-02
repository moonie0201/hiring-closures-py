# hiring-closures

**Everyone can see when a job was posted. Almost nobody records when it stopped being
posted.**

Greenhouse returns `first_published`, Lever returns `createdAt`, Ashby returns
`publishedAt`. One unauthenticated call gets you a posting date and `days_open`, today, for
free. That is not a dataset — that is a field.

This package reads day-by-day observations of postings that appeared on, and stopped
appearing on, public ATS boards. Collection started on 2026-08-26; coverage varies by
observation day and provider. A schedule is not a guarantee that every board was measured.
Check the dates in the file before using it for a current report.

```bash
pip install https://github.com/moonie0201/hiring-closures-py/releases/download/v0.1.2/hiring_closures-0.1.2-py3-none-any.whl
```

Install from the [GitHub release](https://github.com/moonie0201/hiring-closures-py/releases/tag/v0.1.2).
The release includes the wheel, source archive and SHA256SUMS. PyPI publication is not
available for this release.

```python
from hiring_closures import load, recent_closures, company_summary, freshness

rows = load(strict=True)  # free sample, no key, no account
status = freshness(rows)
print(status.status, status.latest_day, status.age_days, status.coverage)
if status.status != "fresh":
    raise RuntimeError("Sample dates need review before a current report")
for r in recent_closures(rows, days=7)[:10]:
    print(r.d, r.provider, r.company, "removed", r.removed)

for s in company_summary(rows)[:10]:
    print(s.company, s.removed, "removed,", s.net, "net,", s.closure_rate)
```

## What a `removed` count means, before you use it

A `removed` record means **a job posting that was returned by a company's public careers
API on one day was no longer returned on a later day.** It is not a statement that anyone
was hired, that a role was cancelled, or that anyone lost a job. Postings also stop being
returned for reasons we cannot observe, including reposting under a new ID, board
migrations, and provider outages.

Read that paragraph before you build anything on this. Everything else here is arithmetic
on top of it.

## The free sample

Six columns, one row per company per day, the last three observation days available.
Publication is scheduled daily; gaps or delays can make this longer than 72 clock hours.
Check [observed coverage](https://moonie0201.github.io/hiring-closures/coverage.json). Published under
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).

| field | meaning |
|---|---|
| `d` | observation date, `YYYY-MM-DD` — our clock, not the provider's |
| `provider` | `greenhouse` \| `lever` \| `ashby` \| `recruitee` \| `rippling` |
| `company` | the ATS board slug, as in [`ats-directory`](https://github.com/moonie0201/ats-directory) |
| `open` | postings the board returned that day |
| `added` | postings first seen that day |
| `removed` | postings the board stopped returning that day |

No job-level rows, no titles, no locations, no URLs, no ids, no free text. Personio
companies are excluded from the free file.

`load()` reads it straight from
`https://raw.githubusercontent.com/moonie0201/hiring-closures/main/data/sample/closures-72h.csv`.
There is no key, no signup, and no rate limit beyond GitHub's own.

## The paid archive

The free file contains the last three available observation days on purpose: CC0 is irrevocable, so anything
published free is permanently outside the asset. The archive is the asset.

1. **The same six columns with no rolling window** — only the dates actually observed
   through the delivered cutoff, with collection beginning 2026-08-26,
   with the providers and cutoff listed in the delivered coverage table. Personio is
   excluded from public and sold exports.
2. **Job-level event rows**: `d, provider, company, job_id, ev, t, loc, dept, url, posted,
   days_open, changed`, where `ev` is `added` / `removed` / `changed`.
3. **Derived metrics are not included in the existing dated bundle.** Bespoke metrics
   or recurring delivery require separate scope and availability agreement. The SDK
   computes only the documented `company_summary` aggregates from supplied rows.

Both load through the same client:

```python
from hiring_closures import load, load_events

archive = load("https://your-delivery-url/archive.csv.gz", headers={"Authorization": "Bearer ..."})
archive = load("~/Downloads/archive.csv.gz")  # or a delivered file

events = load_events("~/Downloads/events-2026-08.jsonl.gz")  # job-level, paid only
```

What you buy is a non-exclusive, non-transferable, non-sublicensable licence to use the
delivered data internally, including in derived analytics. Redistribution of the raw rows,
resale, and republication as a public dataset are not licensed. Data is supplied as
observed, with no warranty of accuracy; see the method note above for what a closure record
does and does not mean.

The [dated-export page](https://moonie0201.github.io/hiring-closures/export.html) lists the
actual bundled cutoff and availability. The free sample's latest date does not update a
previously bundled export. Ask **mooniegilog@gmail.com** about required dates and providers
before ordering; recurring delivery is subject to an agreed scope, not promised by this SDK.

Coverage disclosure for buyers: Recruitee's careers-site API requires an authorization
token from 10 February 2027; Recruitee coverage after that date depends on a migration
already scheduled.

## The honest caveats

**Coverage starts 2026-08-26.** Nothing earlier exists in this dataset and nothing earlier
can be reconstructed. A day we failed to collect is missing, not zero.

**A board's first observed day is a baseline, not hiring.** The first time we see a board, every posting on it is new to the dataset, so there is nothing to diff against. The file publishes that day with `open` and `removed` filled and **`added` empty** (null), so a reader summing `added` never counts a first sighting as growth. This applies to 2026-08-26 and 2026-08-27 for most companies, and to any company on the day it joins the watchlist. The first day on which both sides of the diff were complete snapshots is **2026-08-28**; treat it as the first comparable day.

**The collector under-reports rather than invents.** When a fetch fails, no removal is
recorded and the previous state is left untouched; a board must return empty on two
consecutive runs before any removal is emitted; and when more than 90% of one provider's
companies return an empty board, that provider's results are discarded for the run.

**`days_open` is a lower bound in two known cases.** `posted` is the provider's own
publication date where the provider returns one, and otherwise the first date we saw the
posting. For any posting that was already open on 2026-08-26, and for every Rippling
posting — Rippling supplies a creation date only in a per-job detail call the snapshot does
not make — `days_open` is a lower bound, not a measured time-to-close.

**No personal data.** This dataset describes companies, not people. It contains no names,
no email addresses, no phone numbers, no recruiter or candidate fields, and no job
advertisement text. Job titles and location strings in the paid tier are reproduced as the
employer published them and are not scanned for personal names. If you believe a row
identifies you as an individual, write to mooniegilog@gmail.com and it will be removed
within 7 days and blocked from future rebuilds.

**No advertisement text, ever.** We do not collect, store, or sell job advertisement text.
The body of a job ad is the employer's own copyrighted work; we claim no rights in it and
do not reproduce it.

**Independence.** This is an independent dataset. We are not affiliated with, endorsed by,
or connected to Greenhouse, Lever, Ashby, Recruitee, Rippling, Personio, or any employer
named in it.

**Removal.** If you are an employer and do not want your company listed, email
mooniegilog@gmail.com or open an issue titled `remove: {provider}:{slug}`. The request is
honoured within 48 hours: collection stops within 48 hours and the published file drops the
rows on the next daily rebuild. The slug is added to a blocklist the builder honours on every
subsequent run. Removal is forward-looking: the CC0 dedication is irrevocable, the dataset repository's git history
is public and permanent, and copies already downloaded are outside our control.

## API

| call | what it does |
|---|---|
| `load(source=FREE_SAMPLE_URL, *, headers=None, timeout=30.0, client=None, strict=False)` | closure rows from a URL or a local path; `.csv` and `.csv.gz` both work |
| `load_events(source, ...)` | a paid job-level JSONL file, parsed into dicts |
| `parse(text, *, strict=False)` | the CSV parser on its own, for data you already hold |
| `recent_closures(rows, *, days=7, provider=None, company=None, min_removed=1)` | the last `days` observation days **present in the data**, newest first |
| `freshness(rows, *, as_of=None, max_age_days=1)` | UTC observation age and per-day observed board coverage; no network calls |
| `company_summary(rows)` | one `Summary` per company: `days, open_latest, added, removed, net, closure_rate` |
| `to_dataframe(rows)` | pandas DataFrame; pandas is optional and only this call needs it |

`parse(..., strict=True)` and `load(..., strict=True)` raise `ValueError` on empty or
duplicate CSV header names, including unused extra columns. For this check only, each
name is trimmed of surrounding whitespace, stripped of one leading UTF-8 BOM character,
trimmed again, and casefolded. Thus `removed`, ` REMOVED ` and `\ufeffremoved` collide.
Errors identify the column position (starting at 1), without echoing record values.
This comparison does not rename columns: the six required names must still match the
lowercase names above exactly. A single BOM at the beginning of the file remains accepted.
Unique extra columns are ignored; the six columns may be reordered.

Strict mode also raises on a row whose numeric fields cannot be converted, rather than
skipping it. It adds no other schema, date or count validation. Empty `added` remains
`None` for a baseline observation.

The default `strict=False` preserves permissive parsing: an exactly duplicated header
uses the last column's value, and extra columns (including empty names or differently
spelled names such as ` REMOVED `) are ignored. Names are not normalized in this mode.
Malformed numeric rows are skipped, and missing required names raise in both modes.
Use strict mode to reject ambiguous headers before reading any records.

`recent_closures` windows on the newest date in the file, not on today's date, because the
published file lags the observation by a day and a wall-clock window would silently drop
the newest data.

`freshness` checks observation dates, not the download timestamp. `fresh` means the newest
valid date is at most `max_age_days` old; it does **not** certify collection completeness.
Empty input, invalid dates and future dates yield `unknown`. With no valid dates, the
first/latest day, age and gap counts are `None`, not zero. Invalid-date rows are excluded
from coverage and counted separately. Future dates retain a negative age for inspection.

```python
from datetime import date
from dataclasses import asdict

report = freshness(rows, as_of=date(2026, 10, 2), max_age_days=1)
print(asdict(report))  # serializable metadata; no individual job records
```

`coverage` reports unique `(provider, company)` boards per observed day and baseline-row
counts. `missing_calendar_days` counts dates absent between the file's first and last days.
`boards_missing_latest` counts previously observed boards absent on the newest date; a
missing board is not treated as closed. Neither metric knows the expected watchlist or
why a board is absent. Duplicate company-days are counted in `duplicate_rows` and do not
inflate board counts. Filter rows by provider/company before this check when freshness
of that subset matters. `recent_closures` continues to use observation days, including for
stale archives; call `freshness` explicitly when wall-clock recency matters.

`closure_rate` is `removed / (open on the first day + added after it)` — the share of
postings observed in the window that stopped being returned. It is approximate when days
are missing from the window.

`to_dataframe` is the only call that needs pandas; without it, it raises an `ImportError`
naming the extra. Install the optional dependency with:

```bash
pip install 'hiring-closures[pandas] @ https://github.com/moonie0201/hiring-closures-py/releases/download/v0.1.2/hiring_closures-0.1.2-py3-none-any.whl'
```

## Licences

The **dataset's free sample** is dedicated to the public domain under CC0 1.0. The rows are
our own observations — a posting was visible on this date, and was not visible on that date
— and facts are not copyrightable (*Feist v. Rural Telephone*, 499 U.S. 340 (1991)). CC0 is
here to remove doubt and to waive the database-producer right that some jurisdictions,
including Korea, grant over factual tables regardless of originality — not to assert a
right.

**This package** is MIT.

## Development

For a delivered JSONL or gzipped JSONL file, use
`load_events("delivery.jsonl.gz", strict=True)` to reject malformed JSON and
non-object records with their physical line number. The default remains lenient
and skips these records for compatibility. Strict loading checks record framing,
not the event schema, coverage, source rights, or payment status.

```bash
uv venv && uv pip install -e '.[pandas]' pytest ruff
pytest          # offline: no test in the default suite touches the network
ruff check . && ruff format --check .
```

Contact: mooniegilog@gmail.com
