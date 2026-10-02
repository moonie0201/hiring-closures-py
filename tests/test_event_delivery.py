import gzip

import pytest

from hiring_closures import load_events


@pytest.mark.parametrize("body", ["broken", "[]", "null", "12"])
@pytest.mark.parametrize("compressed", [False, True])
def test_paid_delivery_can_reject_silent_record_loss(tmp_path, body, compressed):
    raw = ('{"synthetic":1}\n\n' + body + "\n").encode()
    path = tmp_path / "events"
    path.write_bytes(gzip.compress(raw) if compressed else raw)
    with pytest.raises(ValueError, match="line 3"):
        load_events(path, strict=True)
    assert load_events(path) == [{"synthetic": 1}]


def test_strict_keeps_valid_unicode_and_empty_lines(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_text('\n{"text":"a\u2028b"}\n\n', encoding="utf-8")
    assert load_events(path, strict=True) == [{"text": "a\u2028b"}]
