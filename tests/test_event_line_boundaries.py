import gzip
import json

import pytest

from hiring_closures import load_events

# str.splitlines() treats U+0085 (NEL), U+2028 (LINE SEPARATOR) and U+2029 (PARAGRAPH
# SEPARATOR) as line breaks even though they are ordinary, legal characters inside a JSON
# string. A JSONL reader built on splitlines() therefore shreds any record whose text
# contains one of these code points, even though json.dumps(ensure_ascii=False) happily
# emits them unescaped and json.loads() happily accepts them.
SEPARATORS = ["", " ", " "]

EVENT_ONE = {
    "d": "2026-08-27",
    "provider": "greenhouse",
    "company": "acme",
    "job_id": "123",
    "ev": "removed",
}


def event_two(separator: str) -> dict:
    return {
        "d": "2026-08-28",
        "provider": "lever",
        "company": "globex",
        "job_id": "456",
        "ev": "changed",
        "description": f"role scope narrowed{separator}reports to VP eng",
    }


def _write(tmp_path, text: str, *, gzipped: bool, name: str = "events.jsonl"):
    blob = text.encode("utf-8")
    if gzipped:
        blob = gzip.compress(blob)
        name += ".gz"
    path = tmp_path / name
    path.write_bytes(blob)
    return path


@pytest.mark.parametrize("separator", SEPARATORS)
@pytest.mark.parametrize("gzipped", [False, True])
def test_line_separator_inside_a_string_value_does_not_split_the_record(
    tmp_path, separator, gzipped
):
    two = event_two(separator)
    text = "\n".join(json.dumps(e, ensure_ascii=False) for e in (EVENT_ONE, two)) + "\n"
    path = _write(tmp_path, text, gzipped=gzipped)

    events = load_events(path)

    assert events == [EVENT_ONE, two]


def test_lf_framing(tmp_path):
    text = "\n".join(json.dumps(e) for e in (EVENT_ONE, event_two(""))) + "\n"
    path = _write(tmp_path, text, gzipped=False)
    assert load_events(path) == [EVENT_ONE, event_two("")]


def test_crlf_framing(tmp_path):
    text = "\r\n".join(json.dumps(e) for e in (EVENT_ONE, event_two(""))) + "\r\n"
    path = _write(tmp_path, text, gzipped=False)
    assert load_events(path) == [EVENT_ONE, event_two("")]


def test_blank_lines_between_records_are_skipped(tmp_path):
    text = json.dumps(EVENT_ONE) + "\n\n\n" + json.dumps(event_two("")) + "\n"
    path = _write(tmp_path, text, gzipped=False)
    assert load_events(path) == [EVENT_ONE, event_two("")]


def test_malformed_json_line_is_ignored_without_losing_the_file(tmp_path):
    text = json.dumps(EVENT_ONE) + "\nnot json\n" + json.dumps(event_two("")) + "\n"
    path = _write(tmp_path, text, gzipped=False)
    assert load_events(path) == [EVENT_ONE, event_two("")]


def test_non_dict_json_values_are_ignored(tmp_path):
    text = (
        json.dumps(EVENT_ONE)
        + "\n"
        + json.dumps([1, 2, 3])
        + "\n"
        + json.dumps("just a string")
        + "\n"
        + json.dumps(42)
        + "\n"
        + json.dumps(event_two(""))
        + "\n"
    )
    path = _write(tmp_path, text, gzipped=False)
    assert load_events(path) == [EVENT_ONE, event_two("")]


def test_final_line_without_trailing_newline(tmp_path):
    text = json.dumps(EVENT_ONE) + "\n" + json.dumps(event_two(""))
    path = _write(tmp_path, text, gzipped=False)
    assert load_events(path) == [EVENT_ONE, event_two("")]


def test_normal_escaped_newline_in_a_value_is_not_a_line_break(tmp_path):
    two = dict(event_two(""))
    two["description"] = "line one\nline two"
    text = "\n".join(json.dumps(e) for e in (EVENT_ONE, two)) + "\n"
    path = _write(tmp_path, text, gzipped=False)
    assert load_events(path) == [EVENT_ONE, two]
