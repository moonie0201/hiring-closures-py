"""Synthetic DEMO regression for the documented delivered-file path examples."""

import gzip
from pathlib import Path

import pytest

from hiring_closures import Closure, load, load_events


@pytest.mark.parametrize("path_type", [str, Path])
@pytest.mark.parametrize("compressed", [False, True])
@pytest.mark.parametrize("events", [False, True])
def test_documented_home_path_loads_delivered_file(
    tmp_path, monkeypatch, path_type, compressed, events
):
    home = tmp_path / "DEMO-home"
    downloads = home / "Downloads"
    downloads.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.chdir(tmp_path)
    if events:
        name = "DEMO-events.jsonl"
        payload = b'{"company":"DEMO-company","ev":"removed"}\n'
        loader = load_events
        expected = [{"company": "DEMO-company", "ev": "removed"}]
    else:
        name = "DEMO-archive.csv"
        payload = b"d,provider,company,open,added,removed\n2026-09-01,DEMO,DEMO-company,2,,0\n"
        loader = load
        expected = [Closure("2026-09-01", "DEMO", "DEMO-company", 2, None, 0)]
    if compressed:
        name += ".gz"
        payload = gzip.compress(payload)
    target = downloads / name
    target.write_bytes(payload)
    assert loader(path_type(f"~/Downloads/{name}")) == expected
    assert target.read_bytes() == payload
