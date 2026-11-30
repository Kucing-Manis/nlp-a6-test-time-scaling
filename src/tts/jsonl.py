"""UTF-8 JSON Lines utilities for single-process experiment logging."""

import json
from collections.abc import Iterator, Mapping
from pathlib import Path
from threading import Lock
from typing import Any


class JSONLError(ValueError):
    """A JSONL record could not be encoded or decoded."""


_write_lock = Lock()


def _invalid_constant(value: str) -> None:
    raise ValueError("non-finite JSON number")


class JSONLWriter:
    """Create a new log, or explicitly opt in to appending to an existing log."""

    def __init__(self, path: str | Path, *, append: bool = False) -> None:
        self.path = Path(path).resolve()
        self._append = append
        self._initialized = False

    def prepare(self) -> None:
        """Reserve the destination before starting work that needs to be logged."""
        self._persist(None)

    def write(self, record: Mapping[str, Any]) -> None:
        try:
            line = (json.dumps(dict(record), ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")
        except (TypeError, ValueError) as error:
            raise JSONLError(f"{self.path}: cannot encode JSON object") from error

        self._persist(line)

    def _persist(self, line: bytes | None) -> None:
        with _write_lock:
            if self._initialized and line is None:
                return
            mode = "r+b" if self._initialized else "a+b" if self._append else "xb"
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
            except OSError as error:
                raise OSError(f"{self.path}: cannot prepare JSONL directory") from error
            try:
                with self.path.open(mode) as stream:
                    if mode != "xb" and stream.seek(0, 2):
                        stream.seek(-1, 2)
                        if stream.read(1) != b"\n":
                            raise JSONLError(f"{self.path}: incomplete final JSONL line")
                    if line is not None:
                        stream.write(line)
                self._initialized = True
            except FileExistsError:
                raise
            except OSError as error:
                raise OSError(f"{self.path}: cannot write JSONL record") from error


def iter_jsonl(path: str | Path) -> Iterator[dict[str, Any]]:
    """Read one JSON object per line, reporting invalid UTF-8 and records by line."""
    path = Path(path)
    with path.open("rb") as stream:
        for number, line in enumerate(stream, 1):
            try:
                record = json.loads(line.decode("utf-8"), parse_constant=_invalid_constant)
                if not isinstance(record, dict):
                    raise ValueError("expected a JSON object")
            except ValueError as error:
                raise JSONLError(f"{path}:{number}: invalid JSON object") from error
            yield record
