import gzip

import pytest

import hiring_closures

HEADER = "d,provider,company,open,added,removed"

VALID_ROW = "2026-09-06,DEMO,DEMO,1,,0"

BAD_NUMERIC_TEXT = (
    "\n".join(
        [
            HEADER,
            VALID_ROW,
            "2026-09-06,DEMO,DEMO,notanumber,0,0",
        ]
    )
    + "\n"
)

TRUNCATED_TEXT = (
    "\n".join(
        [
            HEADER,
            VALID_ROW,
            "2026-09-06,DEMO,DEMO,1",
        ]
    )
    + "\n"
)

MULTILINE_THEN_BAD_TEXT = (
    "\n".join(
        [
            HEADER,
            '2026-09-06,DEMO,"DEMO\nMULTI",1,,0',
            "2026-09-06,DEMO,DEMO,DEMO_LEAK,0,0",
        ]
    )
    + "\n"
)


def test_valid_row_strict_returns_baseline_added_none():
    text = HEADER + "\n" + VALID_ROW + "\n"

    rows = hiring_closures.parse(text, strict=True)

    assert len(rows) == 1
    assert rows[0].added is None


def test_strict_true_raises_on_bad_numeric_row_line_3():
    with pytest.raises(ValueError, match=r"line 3"):
        hiring_closures.parse(BAD_NUMERIC_TEXT, strict=True)


def test_strict_true_raises_on_truncated_row_line_3():
    with pytest.raises(ValueError, match=r"line 3"):
        hiring_closures.parse(TRUNCATED_TEXT, strict=True)


def test_strict_false_default_skips_bad_row():
    rows = hiring_closures.parse(BAD_NUMERIC_TEXT)

    assert len(rows) == 1
    assert rows[0].added is None


def test_multiline_quoted_company_before_bad_record_errors_on_line_4():
    with pytest.raises(ValueError, match=r"line 4") as exc_info:
        hiring_closures.parse(MULTILINE_THEN_BAD_TEXT, strict=True)

    assert "DEMO_LEAK" not in str(exc_info.value)
    assert exc_info.value.__suppress_context__ is True


def test_explicit_false_preserves_default_skip_behavior():
    assert hiring_closures.parse(BAD_NUMERIC_TEXT, strict=False) == hiring_closures.parse(
        BAD_NUMERIC_TEXT
    )


def test_load_plain_strict_propagates_error_and_preserves_bytes(tmp_path):
    csv_path = tmp_path / "closures.csv"
    original_bytes = BAD_NUMERIC_TEXT.encode("utf-8")
    csv_path.write_bytes(original_bytes)

    with pytest.raises(ValueError, match=r"line 3"):
        hiring_closures.load(str(csv_path), strict=True)

    assert csv_path.read_bytes() == original_bytes


def test_load_gzip_strict_propagates_error_and_preserves_bytes(tmp_path):
    gz_path = tmp_path / "closures.csv.gz"
    original_bytes = gzip.compress(BAD_NUMERIC_TEXT.encode("utf-8"))
    gz_path.write_bytes(original_bytes)

    with pytest.raises(ValueError, match=r"line 3"):
        hiring_closures.load(str(gz_path), strict=True)

    assert gz_path.read_bytes() == original_bytes
