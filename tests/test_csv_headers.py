"""Synthetic header ambiguity checks; no network or published data."""

import gzip

import pytest

from hiring_closures import COLUMNS, Closure, load, parse

HEADER = ",".join(COLUMNS)
ROW = "2026-10-01,DEMO,DEMO,10,,2"
EXPECTED = [Closure("2026-10-01", "DEMO", "DEMO", 10, None, 2)]


@pytest.mark.parametrize("name", COLUMNS + ("note",))
@pytest.mark.parametrize("variant", ["{}", " {} ", "\ufeff{}", " \ufeff {} "])
def test_strict_rejects_duplicate_headers(name, variant):
    duplicate = variant.format(name)
    header = HEADER + (",note" if name == "note" else "")
    with pytest.raises(ValueError, match="duplicate column"):
        parse(header + "," + duplicate + "\n" + ROW + ",99,99\n", strict=True)


@pytest.mark.parametrize("name", ["REMOVED", "NOTE"])
def test_strict_rejects_casefold_duplicates(name):
    header = HEADER + (",note" if name == "NOTE" else "")
    with pytest.raises(ValueError, match="duplicate column"):
        parse(header + "," + name + "\n", strict=True)


@pytest.mark.parametrize("empty", ["", " ", "\t", "\ufeff", " \ufeff "])
def test_strict_rejects_empty_extra_header(empty):
    with pytest.raises(ValueError, match="empty column at position 7"):
        parse(HEADER + "," + empty + "\n" + ROW + ",ignored\n", strict=True)


@pytest.mark.parametrize("strict", [False, True])
@pytest.mark.parametrize("prefix", ["", "\ufeff"])
def test_normal_bom_reordered_and_unique_extra_headers(strict, prefix):
    text = prefix + "note,removed,added,open,company,provider,d\n"
    text += "ignored,2,,10,DEMO,DEMO,2026-10-01\n"
    assert parse(text, strict=strict) == EXPECTED
    assert parse(prefix + HEADER + "\n", strict=strict) == []


@pytest.mark.parametrize("strict", [False, True])
@pytest.mark.parametrize("header", ["", "d,provider", HEADER.replace("removed", " REMOVED ")])
def test_required_names_are_not_automatically_remapped(header, strict):
    with pytest.raises(ValueError, match="missing column"):
        parse(header + "\n", strict=strict)


def test_non_strict_keeps_last_exact_duplicate_and_ignores_distinct_extras():
    assert parse(HEADER + ",removed\n" + ROW + ",99\n", strict=False)[0].removed == 99
    assert parse(HEADER + ",removed\n" + ROW.replace(",,2", ",,99") + ",2\n")[0].removed == 2
    for extra in [" REMOVED ", "\ufeffremoved", "", " ", "note,note"]:
        text = HEADER + "," + extra + "\n" + ROW + ",99,99\n"
        assert parse(text, strict=False) == parse(text) == EXPECTED


@pytest.mark.parametrize("compressed", [False, True])
def test_local_load_forwards_strict_header_validation(tmp_path, compressed):
    content = ("\ufeff" + HEADER + ",removed\n" + ROW + ",99\n").encode()
    payload = gzip.compress(content) if compressed else content
    path = tmp_path / ("DEMO.csv.gz" if compressed else "DEMO.csv")
    path.write_bytes(payload)
    with pytest.raises(ValueError, match="duplicate column"):
        load(path, strict=True)
    assert load(path)[0].removed == 99
    assert path.read_bytes() == payload
