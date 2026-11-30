"""Pinned development sources and reproducible pilot subset preparation."""

import json
import platform
import re
from collections import defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from random import Random

from .jsonl import JSONLWriter


@dataclass(frozen=True)
class Source:
    benchmark: str
    dataset: str
    config: str
    split: str
    revision: str


SOURCES = (
    Source("gsm8k", "openai/gsm8k", "main", "train", "740312add88f781978c0658806c59bc2815b9866"),
    Source("gsm-symbolic", "apple/GSM-Symbolic", "main", "test", "93b5b3758d9d9841ffe81d6cd2ae2b030685b078"),
    Source("math", "rasbt/math_full_minus_math500", "default", "train", "7c5daab419a8d9bf26dd81cd3cdf6693cd94648c"),
)


@dataclass(frozen=True)
class Question:
    question_id: str
    benchmark: str
    question_text: str
    reference_answer: str
    source_dataset: str
    source_config: str
    source_split: str
    source_example_id: str
    source_revision: str
    source_row_index: int
    template_id: int | None = None
    instance_id: int | None = None
    metadata: dict[str, str | int] = field(default_factory=dict)


def _text(row: Mapping[str, object], key: str) -> str:
    value = row.get(key)
    if isinstance(value, str) and value.strip():
        return value
    raise ValueError(f"{key} must be a nonblank string")


def _id(row: Mapping[str, object], key: str) -> int:
    value = row.get(key)
    if type(value) is int and value >= 0:
        return value
    raise ValueError(f"{key} must be a nonnegative integer")


def extract_gsm_answer(answer: str) -> str:
    last_line = answer.rstrip().rsplit("\n", 1)[-1]
    marker = re.fullmatch(
        r"####[ \t]+([+-]?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)(?:\.[0-9]+)?)",
        last_line,
    )
    if marker is None:
        raise ValueError("answer must end in a '#### <number>' line")
    return marker[1]


def normalize_question(source: Source, row_index: int, row: Mapping[str, object]) -> Question:
    template = instance = None
    metadata = {}
    try:
        answer = _text(row, "answer")
        if source.benchmark == "math":
            text = _text(row, "problem")
            example_id = str(_id(row, "unique_id"))
            metadata = {"subject": _text(row, "type"), "difficulty": _text(row, "level")}
        else:
            text = _text(row, "question")
            answer = extract_gsm_answer(answer)
            if source.benchmark == "gsm-symbolic":
                template = _id(row, "id")
                instance = _id(row, "instance")
                example_id = f"{template}:{instance}"
                metadata = {"original_gsm8k_test_id": _id(row, "original_id")}
            else:
                example_id = f"{source.revision}:{row_index}"
    except ValueError as error:
        raise ValueError(f"{source.dataset}/{source.config}/{source.split} row {row_index}: {error}") from error

    return Question(
        f"{source.benchmark}:{source.config}:{source.split}:{example_id}", source.benchmark,
        text, answer, source.dataset, source.config, source.split, example_id, source.revision,
        row_index, template, instance, metadata,
    )


def sample_questions(
    source: Source, rows: Sequence[Mapping[str, object]], *, count: int, seed: int,
) -> list[Question]:
    rng = Random(seed)
    if source.benchmark == "gsm-symbolic":
        groups: dict[int, dict[int, int]] = defaultdict(dict)
        for index, row in enumerate(rows):
            try:
                template, instance = _id(row, "id"), _id(row, "instance")
                if instance in groups[template]:
                    raise ValueError(f"duplicate template/instance {template}:{instance}")
            except ValueError as error:
                raise ValueError(f"{source.dataset}/{source.config}/{source.split} row {index}: {error}") from error
            groups[template][instance] = index
        if len(groups) < count:
            raise ValueError(f"{source.dataset}: need {count} distinct templates, found {len(groups)}")
        indices = [groups[template][rng.choice(sorted(groups[template]))]
                   for template in sorted(rng.sample(sorted(groups), count))]
    else:
        if len(rows) < count:
            raise ValueError(f"{source.dataset}: need {count} rows, found {len(rows)}")
        indices = sorted(rng.sample(range(len(rows)), count))
    questions = [normalize_question(source, index, rows[index]) for index in indices]
    if len({question.question_id for question in questions}) != count:
        raise ValueError(f"{source.dataset}: duplicate selected question IDs")
    return questions


def prepare_pilot(
    output: Path,
    load_dataset: Callable[..., Sequence[Mapping[str, object]]],
    *,
    datasets_version: str,
    count: int = 20,
    seed: int = 42,
) -> None:
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    if count < 1:
        raise ValueError("count must be positive")
    questions = []
    sources = []
    for source in SOURCES:
        rows = load_dataset(source.dataset, name=source.config, split=source.split,
                            revision=source.revision, token=False)
        selected = sample_questions(source, rows, count=count, seed=seed)
        sources.append({
            **asdict(source),
            "source_row_count": len(rows),
            "selected_template_ids": [q.template_id for q in selected if q.template_id is not None],
            "selected": [
                {"question_id": q.question_id, "source_example_id": q.source_example_id,
                 "source_row_index": q.source_row_index, "template_id": q.template_id,
                 "instance_id": q.instance_id} for q in selected
            ],
        })
        questions.extend(selected)

    manifest = {
        "schema_version": 1,
        "seed": seed,
        "questions_per_benchmark": count,
        "sampling": "independent Python Random per benchmark, without replacement; one instance per GSM-Symbolic template",
        "python_version": platform.python_version(),
        "datasets_version": datasets_version,
        "sources": sources,
    }
    output.mkdir(parents=True, exist_ok=False)
    writer = JSONLWriter(output / "questions.jsonl")
    for question in questions:
        writer.write(asdict(question))
    with (output / "manifest.json").open("x", encoding="utf-8") as file:
        json.dump(manifest, file, indent=2)
        file.write("\n")
