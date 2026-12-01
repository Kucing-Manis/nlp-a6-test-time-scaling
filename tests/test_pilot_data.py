import json
from random import Random
from unittest.mock import Mock

import pytest

from tts.jsonl import iter_jsonl
from tts.pilot_data import SOURCES, extract_gsm_answer, normalize_question, prepare_math_level5, prepare_pilot, sample_questions


GSM8K, SYMBOLIC, MATH = SOURCES


def synthetic_rows(source):
    gsm = {"question": "  A synthetic question?\n", "answer": "Working\n#### -1,200.50\n"}
    if source == GSM8K:
        return [dict(gsm) for _ in range(30)]
    if source == SYMBOLIC:
        return [dict(gsm, id=template, instance=instance, original_id=template + 100)
                for template in range(30) for instance in range(3)]
    return [dict(problem="  Evaluate $x$.\n", answer=r"\frac{1}{2}", unique_id=index,
                 type="Algebra", level="Level 3") for index in range(30)]


def test_normalization_preserves_text_answer_and_provenance():
    gsm = normalize_question(GSM8K, 2, synthetic_rows(GSM8K)[2])
    assert gsm.question_text == "  A synthetic question?\n"
    assert gsm.reference_answer == "-1,200.50"
    assert gsm.question_id == f"gsm8k:main:train:{GSM8K.revision}:2"
    symbolic = normalize_question(SYMBOLIC, 8, synthetic_rows(SYMBOLIC)[8])
    assert symbolic.question_id == "gsm-symbolic:main:test:2:2"
    assert (symbolic.template_id, symbolic.instance_id) == (2, 2)
    assert symbolic.metadata == {"original_gsm8k_test_id": 102}
    math = normalize_question(MATH, 3, synthetic_rows(MATH)[3])
    assert math.reference_answer == r"\frac{1}{2}"
    assert math.question_text == "  Evaluate $x$.\n"
    assert math.question_id == "math:default:train:3"
    assert math.metadata == {"subject": "Algebra", "difficulty": "Level 3"}


@pytest.mark.parametrize("bad", ["42", "#### ", "#### 42 extra", "#### 42\nmore work"])
def test_malformed_gsm_answer(bad):
    with pytest.raises(ValueError, match="#### <number>"):
        extract_gsm_answer(bad)


@pytest.mark.parametrize(("source", "column", "value"), [
    (GSM8K, "question", None), (SYMBOLIC, "instance", True),
    (MATH, "answer", " "), (MATH, "unique_id", "1"),
])
def test_invalid_required_source_field(source, column, value):
    row = synthetic_rows(source)[0]
    if value is None:
        del row[column]
    else:
        row[column] = value
    with pytest.raises(ValueError, match=f"row 0: {column}"):
        normalize_question(source, 0, row)


@pytest.mark.parametrize("source", SOURCES)
def test_sampling_is_deterministic_and_without_replacement(source):
    rows = synthetic_rows(source)
    selected = sample_questions(source, rows, count=20, seed=42)
    assert selected == sample_questions(source, rows, count=20, seed=42)
    assert selected != sample_questions(source, rows, count=20, seed=43)
    assert len({q.source_row_index for q in selected}) == 20
    if source == SYMBOLIC:
        assert [q.template_id for q in selected] == sorted({q.template_id for q in selected})
    else:
        assert [q.source_row_index for q in selected] == sorted(q.source_row_index for q in selected)


def test_rejects_bad_selected_answer_and_duplicate_template_instance():
    row = synthetic_rows(MATH)[0]
    with pytest.raises(ValueError, match="row 0: answer"):
        sample_questions(MATH, [dict(row, answer="")], count=1, seed=42)
    row = synthetic_rows(SYMBOLIC)[0]
    with pytest.raises(ValueError, match="duplicate template/instance"):
        sample_questions(SYMBOLIC, [row, row], count=1, seed=42)


def test_manifest_matches_jsonl_and_pins_downloads(tmp_path):
    loader = Mock(side_effect=[synthetic_rows(source) for source in SOURCES])
    output = tmp_path / "subset"
    prepare_pilot(output, loader, datasets_version="mocked")
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    questions = list(iter_jsonl(output / "questions.jsonl"))
    assert len(questions) == 60
    assert manifest["seed"] == 42
    assert manifest["questions_per_benchmark"] == 20
    assert manifest["datasets_version"] == "mocked"
    for source, call, entry in zip(SOURCES, loader.call_args_list, manifest["sources"], strict=True):
        assert call.args == (source.dataset,)
        assert call.kwargs == dict(name=source.config, split=source.split, revision=source.revision, token=False)
        assert entry["revision"] == source.revision
        selected = [q for q in questions if q["benchmark"] == source.benchmark]
        assert [q["question_id"] for q in entry["selected"]] == [q["question_id"] for q in selected]
        assert entry["selected_template_ids"] == [q["template_id"] for q in selected if q["template_id"] is not None]
    with pytest.raises(FileExistsError, match="already exists"):
        prepare_pilot(output, loader, datasets_version="mocked")
    assert loader.call_count == 3


def test_level5_sampling_filters_before_using_references_and_records_provenance(tmp_path):
    rows = [dict(row, problem=f"Synthetic problem {index}.", level="Level 5" if index != 3 else "Level 4")
            for index, row in enumerate(synthetic_rows(MATH))]
    previous = [
        {"question_id": "math:default:train:0", "question_text": "Text changed under the same ID"},
        {"question_id": "gsm8k:previous", "question_text": " Synthetic\n  problem 1. "},
        {"question_id": "math:default:train:999", "question_text": "Synthetic problem 2."},
    ]
    identity = {"manifest_sha256": "manifest-digest", "questions_sha256": "questions-digest"}
    loader = Mock(return_value=rows)
    output = tmp_path / "level5"
    prepare_math_level5(output, loader, datasets_version="mocked",
                        comparative_questions=previous, comparative_identity=identity)
    loader.assert_called_once_with(MATH.dataset, name=MATH.config, split=MATH.split, revision=MATH.revision, token=False)
    expected = sorted(Random(42).sample(range(4, 30), 20))
    questions = list(iter_jsonl(output / "questions.jsonl"))
    manifest = json.loads((output / "manifest.json").read_bytes())
    assert [q["source_row_index"] for q in questions] == expected
    assert [q["question_id"] for q in questions] == [f"math:default:train:{index}" for index in expected]
    assert all(q["metadata"]["difficulty"] == "Level 5" and q["source_revision"] == MATH.revision for q in questions)
    assert manifest["eligible_question_count"] == 26
    assert manifest["selected_subject_distribution"] == {"Algebra": 20}
    assert manifest["seed"] == 42 and manifest["difficulty_filter"] == "Level 5"
    assert manifest["datasets_version"] == "mocked" and manifest["python_version"]
    assert manifest["exclusion"]["excluded_development_question_ids"] == [q["question_id"] for q in previous]
    assert manifest["exclusion"]["excluded_level5_source_question_ids"] == [f"math:default:train:{i}" for i in range(3)]
    assert manifest["exclusion"]["comparative_questions_sha256"] == "questions-digest"
    source, = manifest["sources"]
    assert source["revision"] == MATH.revision
    assert [q["question_id"] for q in source["selected"]] == [q["question_id"] for q in questions]

    for row in rows:
        row["answer"] = "Unsupported synthetic reference"
    second = tmp_path / "repeat"
    prepare_math_level5(second, loader, datasets_version="mocked",
                        comparative_questions=previous, comparative_identity=identity)
    repeat = list(iter_jsonl(second / "questions.jsonl"))
    assert [q["source_row_index"] for q in repeat] == expected
    assert all(q["reference_answer"] == "Unsupported synthetic reference" for q in repeat)
    with pytest.raises(FileExistsError, match="already exists"):
        prepare_math_level5(second, loader, datasets_version="mocked",
                            comparative_questions=previous, comparative_identity=identity)


def test_level5_requires_twenty_eligible_rows(tmp_path):
    rows = [dict(row, level="Level 5") for row in synthetic_rows(MATH)[:20]]
    output = tmp_path / "level5"
    with pytest.raises(ValueError, match="Need 20 eligible Level 5 questions, found 19"):
        prepare_math_level5(output, Mock(return_value=rows), datasets_version="mocked",
                            comparative_questions=[{"question_id": "math:default:train:0", "question_text": "Different"}],
                            comparative_identity={})
    assert not output.exists()
