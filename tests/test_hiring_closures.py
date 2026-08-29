import gzip
import sys

import pytest

from hiring_closures import (
    FREE_SAMPLE_URL,
    Closure,
    company_summary,
    load,
    load_events,
    parse,
    recent_closures,
    to_dataframe,
)


def test_parse_types_and_order(rows):
    assert len(rows) == 8
    assert rows[0] == Closure("2026-08-26", "ashby", "sortahq", 2, None, 0)  # baseline day
    assert all(isinstance(r.open, int) for r in rows)


def test_parse_rejects_a_file_that_is_not_a_closures_file():
    with pytest.raises(ValueError, match="missing column"):
        parse("provider,company\ngreenhouse,acme\n")


def test_parse_skips_a_malformed_line_without_losing_the_file():
    text = "d,provider,company,open,added,removed\n2026-08-26,greenhouse,acme,x,1,0\n"
    assert parse(text) == []


@pytest.mark.parametrize("suffix", [".csv", ".csv.gz"])
def test_load_from_a_local_file_plain_or_gzipped(tmp_path, sample_csv, sample_gz, suffix):
    path = tmp_path / f"closures{suffix}"
    path.write_bytes(sample_gz if suffix.endswith(".gz") else sample_csv.encode())
    assert len(load(path)) == 8


def test_load_over_http_without_touching_the_network(mock_client):
    loaded = load("https://example.invalid/closures.csv.gz", client=mock_client)
    assert len(loaded) == 8


def test_load_raises_on_a_bad_response(mock_client):
    with pytest.raises(Exception, match="404"):
        load("https://example.invalid/missing.csv", client=mock_client)


def test_load_events_parses_jsonl(tmp_path):
    path = tmp_path / "events.jsonl.gz"
    path.write_bytes(
        gzip.compress(
            b'{"d":"2026-08-27","provider":"ashby","company":"acme","ev":"removed"}\n\nnot json\n'
        )
    )
    events = load_events(path)
    assert [e["ev"] for e in events] == ["removed"]


def test_recent_closures_windows_on_days_present_not_wall_clock(rows):
    hit = recent_closures(rows, days=2)
    assert [(r.d, r.company) for r in hit] == [
        ("2026-08-28", "acme"),
        ("2026-08-27", "acme"),
        ("2026-08-27", "sortahq"),
    ]
    assert [r.company for r in recent_closures(rows, days=1)] == ["acme"]


def test_recent_closures_filters(rows):
    assert [r.company for r in recent_closures(rows, days=7, provider="ashby")] == ["sortahq"]
    assert [r.company for r in recent_closures(rows, days=7, company="globex")] == []
    assert [r.d for r in recent_closures(rows, days=7, min_removed=2)] == [
        "2026-08-28",
        "2026-08-27",
    ]


def test_recent_closures_handles_empty_and_zero_days(rows):
    assert recent_closures([]) == []
    assert len(recent_closures(rows, days=0)) == 1  # clamped to the newest day


def test_company_summary(rows):
    summaries = company_summary(rows)
    assert [s.company for s in summaries] == ["acme", "sortahq", "globex"]

    acme = summaries[0]
    assert (acme.days, acme.first_day, acme.last_day) == (3, "2026-08-26", "2026-08-28")
    # Day one's `added` is null (baseline) and never counted; 1 added afterwards.
    assert (acme.open_latest, acme.added, acme.removed, acme.net) == (7, 1, 4, -3)
    # 10 open on day one + 1 added afterwards = 11 postings observed; 4 stopped answering.
    assert acme.closure_rate == pytest.approx(4 / 11, abs=1e-4)

    assert summaries[1].closure_rate == 0.5  # sortahq: 1 of 2
    assert summaries[2].closure_rate == 0.0  # globex: nothing removed
    assert summaries[2].net == 1  # day-one baseline (4 open) is not growth; +1 on 08-27


def test_to_dataframe(rows):
    pd = pytest.importorskip("pandas")
    frame = to_dataframe(rows)
    assert isinstance(frame, pd.DataFrame)
    assert list(frame.columns) == ["d", "provider", "company", "open", "added", "removed"]
    assert len(frame) == 8
    assert list(to_dataframe(company_summary(rows)).columns)[:2] == ["provider", "company"]
    assert list(to_dataframe([{"ev": "removed"}]).columns) == ["ev"]


def test_to_dataframe_without_pandas_says_what_to_install(monkeypatch, rows):
    monkeypatch.setitem(sys.modules, "pandas", None)
    with pytest.raises(ImportError, match=r"hiring-closures\[pandas\]"):
        to_dataframe(rows)


def test_free_sample_url_matches_the_file_the_dataset_repo_publishes():
    # The dataset repo's workflow writes data/sample/closures-72h.{csv,jsonl} and nothing
    # else. If that name ever changes, this fails here rather than 404-ing for pip users.
    assert FREE_SAMPLE_URL.endswith("data/sample/closures-72h.csv")


@pytest.mark.network
def test_free_sample_url_is_actually_published():
    # Deselected by default (addopts -m 'not network'); run with `pytest -m network`.
    import httpx

    response = httpx.head(FREE_SAMPLE_URL, follow_redirects=True, timeout=30.0)
    assert response.status_code == 200, f"{FREE_SAMPLE_URL} -> {response.status_code}"


def test_baseline_day_added_is_none_and_never_summed(rows):
    day_one = [r for r in rows if r.d == "2026-08-26"]
    assert day_one and all(r.added is None for r in day_one)
    acme = next(s for s in company_summary(rows) if s.company == "acme")
    assert acme.added == 1  # 2026-08-27 only; the baseline day contributes nothing
