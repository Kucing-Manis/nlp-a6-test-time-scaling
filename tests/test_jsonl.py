from concurrent.futures import ThreadPoolExecutor

import pytest

from tts.jsonl import JSONLError, JSONLWriter, iter_jsonl


def test_jsonl_utf8_and_explicit_append(tmp_path):
    path = tmp_path / "nested" / "attempts.jsonl"
    writer = JSONLWriter(path)
    writer.write({"content": "数\n学", "usage": None})
    assert "数" in path.read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        JSONLWriter(path).write({"other": 1})
    JSONLWriter(path, append=True).write({"other": 2})
    assert list(iter_jsonl(path)) == [{"content": "数\n学", "usage": None}, {"other": 2}]


@pytest.mark.parametrize("bad_line", [b"broken", b"\xff", b"[]", b'{"x": NaN}', b""])
def test_invalid_records_report_line_number(tmp_path, bad_line):
    path = tmp_path / "attempts.jsonl"
    path.write_bytes(b"{}\n" + bad_line + b"\n")
    with pytest.raises(JSONLError, match="attempts.jsonl:2"):
        list(iter_jsonl(path))


def test_write_rejects_non_json_data_and_partial_tail(tmp_path):
    path = tmp_path / "attempts.jsonl"
    with pytest.raises(JSONLError, match="cannot encode"):
        JSONLWriter(path).write({"invalid": float("inf")})
    assert not path.exists()
    path.write_bytes(b'{"partial":')
    with pytest.raises(JSONLError, match="incomplete final"):
        JSONLWriter(path, append=True).write({"valid": True})
    assert path.read_bytes() == b'{"partial":'


def test_storage_errors_include_the_log_path(tmp_path):
    parent = tmp_path / "file"
    parent.touch()
    with pytest.raises(OSError, match="attempts.jsonl"):
        JSONLWriter(parent / "attempts.jsonl").write({"x": 1})
    with pytest.raises(OSError, match="missing.jsonl"):
        list(iter_jsonl(tmp_path / "missing.jsonl"))


def test_concurrent_writers_do_not_interleave(tmp_path):
    path = tmp_path / "attempts.jsonl"

    def write(number):
        JSONLWriter(path, append=True).write({"number": number, "text": "字" * 4096})

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(write, range(24)))
    records = list(iter_jsonl(path))
    assert sorted(record["number"] for record in records) == list(range(24))
    assert all(record["text"] == "字" * 4096 for record in records)
