import gzip

import hiring_closures

HEADER = "d,provider,company,open,added,removed"
ROW = "2026-09-06,DEMO,DEMO,1,,0"
CSV_WITH_BOM = ("\ufeff" + HEADER + "\n" + ROW + "\n").encode("utf-8")


def test_parse_accepts_utf8_bom_at_start_without_changing_strict_numeric_behavior():
    rows = hiring_closures.parse(CSV_WITH_BOM.decode("utf-8"), strict=True)

    assert rows == [hiring_closures.Closure("2026-09-06", "DEMO", "DEMO", 1, None, 0)]


def test_load_accepts_utf8_bom_in_plain_and_gzip_local_files(tmp_path):
    plain = tmp_path / "closures.csv"
    gzipped = tmp_path / "closures.csv.gz"
    plain.write_bytes(CSV_WITH_BOM)
    gzipped.write_bytes(gzip.compress(CSV_WITH_BOM))

    expected = [hiring_closures.Closure("2026-09-06", "DEMO", "DEMO", 1, None, 0)]

    assert hiring_closures.load(plain, strict=True) == expected
    assert hiring_closures.load(gzipped, strict=True) == expected
