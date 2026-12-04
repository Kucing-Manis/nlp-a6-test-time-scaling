"""Pinned development sources and reproducible pilot subset preparation."""

import hashlib
import json
import platform
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path
from random import Random

from .jsonl import JSONLWriter, iter_jsonl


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
MATH_SOURCE = SOURCES[2]
MATH_LEVEL5 = "Level 5"
MATH_LEVEL5_SUBSET = Path("artifacts/pilot-data/math-level5-seed-42")
AIME_SOURCE = Source("aime", "Pandores/aime-1983-2025", "default", "train", "8836c8d579b5b303336c0ce12b91288ee2a8b0cf")
AIME_SUBSET = Path("artifacts/pilot-data/aime-seed-42")
AIME_LATE_PROPOSAL = Path("artifacts/pilot-data/aime-late-dev50-seed-42")
AIME_LATE_SUBSET = AIME_LATE_PROPOSAL.with_name("aime-late-dev50-seed-42-v2")
AIME_AMENDMENT = "eligibility-amendment-v2.json"
AIME_AUDIT = Path("artifacts/dataset-audits/aime")
AIME_ALLOCATION = {"1-5": 5, "6-10": 5, "11-15": 10}
AIME_LATE_ALLOCATION = {"1-5": 0, "6-10": 0, "11-15": 50}
AIME_ELIGIBLE = {"1-5": 317, "6-10": 307, "11-15": 308}
AIME_AMENDED_ELIGIBLE = {**AIME_ELIGIBLE, "11-15": 307}
OLYMMATH_SOURCE = Source("olymmath-hard", "RUC-AIBOX/OlymMATH", "en-hard", "test",
                         "b30d1a2812371c1675d3f1ea28b9026a3b0b4eea")
OLYMMATH_AUDIT = Path("artifacts/dataset-audits/olymmath-hard")
OLYMMATH_SUBSET = Path("artifacts/pilot-data/olymmath-hard-seed-42")
OLYMMATH_FILENAME = "OlymMATH-EN-HARD.jsonl"
OLYMMATH_SHA256 = "f43b48f5569a5e6d3068e110f8ce6c5ec641ba4d6ba06d9a91a1c944526b7be4"
OLYMMATH_APPROVED_ROWS = (0, 12, 17, 18, 33, 34, 44, 80, 95, 97)
OLYMMATH_AUDIT_HASHES = {
    "source-metadata.json": "15af29089ac7581442486a234facfc9e17883ceafd4989a49228aa17412026a1",
    "audit-summary.json": "4062f1f9a3e83bc74a30ba10254d87a71d0bfb8916d685b02f6f1c5b3fda96bb",
    "proposed-development.json": "2fd01661f5b5cae5fab07aedfaf42e9b4e619701603348eb025e3503b7399982",
    "answer-compatibility.json": "0861a744a4c633a3800ecbaf1d89cce9bf53e5f6fc88bb09aa7528dd1910bc82",
}
OLYMMATH_SUBJECTS = {"Algebra", "Combinatorics", "Geometry", "Number Theory"}
OLYMMATH_SCALAR_TYPES = {"integer", "rational", "radical", "numeric_expression", "decimal", "symbolic_constant"}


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
        sources.append(_source_manifest(source, rows, selected))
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
    _write_subset(output, questions, manifest)


def _source_manifest(source: Source, rows: Sequence, selected: list[Question]) -> dict:
    return {
        **asdict(source),
        "source_row_count": len(rows),
        "selected_template_ids": [q.template_id for q in selected if q.template_id is not None],
        "selected": [
            {"question_id": q.question_id, "source_example_id": q.source_example_id,
             "source_row_index": q.source_row_index, "template_id": q.template_id,
             "instance_id": q.instance_id} for q in selected
        ],
    }


def _write_subset(output: Path, questions: list[Question], manifest: dict, *, record_content_hash=False) -> None:
    output.mkdir(parents=True, exist_ok=False)
    writer = JSONLWriter(output / "questions.jsonl")
    for question in questions:
        writer.write(asdict(question))
    if "eligibility_amendment" in manifest:
        manifest["corrected_questions_sha256"] = _sha256(writer.path)
    if record_content_hash:
        manifest["questions_sha256"] = _sha256(writer.path)
    with (output / "manifest.json").open("x", encoding="utf-8") as file:
        json.dump(manifest, file, indent=2)
        file.write("\n")


def prepare_math_level5(
    output: Path,
    load_dataset: Callable[..., Sequence[Mapping[str, object]]],
    *,
    datasets_version: str,
    comparative_questions: list[dict],
    comparative_identity: dict,
) -> None:
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    source = MATH_SOURCE
    count, seed = 20, 42
    rows = load_dataset(source.dataset, name=source.config, split=source.split,
                        revision=source.revision, token=False)
    excluded_ids = {question["question_id"] for question in comparative_questions}
    excluded_texts = {" ".join(question["question_text"].split()) for question in comparative_questions}
    excluded_source_ids = []
    eligible_indices = []
    for row_index, row in enumerate(rows):
        if _text(row, "level") != MATH_LEVEL5:
            continue
        question_id = f"{source.benchmark}:{source.config}:{source.split}:{_id(row, 'unique_id')}"
        if question_id in excluded_ids or " ".join(_text(row, "problem").split()) in excluded_texts:
            excluded_source_ids.append(question_id)
        else:
            eligible_indices.append(row_index)

    if len(eligible_indices) < count:
        raise ValueError(f"Need {count} eligible Level 5 questions, found {len(eligible_indices)}")
    selected_indices = sorted(Random(seed).sample(eligible_indices, count))
    questions = [normalize_question(source, row_index, rows[row_index]) for row_index in selected_indices]
    if len({question.question_id for question in questions}) != count:
        raise ValueError("MATH source contains duplicate selected question IDs")

    manifest = {
        "schema_version": 1,
        "seed": seed,
        "questions_per_benchmark": count,
        "difficulty_filter": MATH_LEVEL5,
        "sampling": "Python Random without replacement over eligible source rows in pinned row order; output in source row order",
        "eligible_question_count": len(eligible_indices),
        "selected_subject_distribution": dict(sorted(Counter(q.metadata["subject"] for q in questions).items())),
        "python_version": platform.python_version(),
        "datasets_version": datasets_version,
        "exclusion": {
            "policy": "Comparative question ID or exact question text after whitespace collapse",
            "comparative_manifest_sha256": comparative_identity["manifest_sha256"],
            "comparative_questions_sha256": comparative_identity["questions_sha256"],
            "excluded_development_question_ids": [q["question_id"] for q in comparative_questions],
            "excluded_level5_source_question_ids": excluded_source_ids,
        },
        "sources": [_source_manifest(source, rows, questions)],
    }
    _write_subset(output, questions, manifest)


def aime_example_id(year: int, variant: str, number: int) -> str:
    if type(year) is not int or not 1983 <= year <= 2025 or type(number) is not int or not 1 <= number <= 15:
        raise ValueError("Invalid AIME year or problem number")
    variants = ("AIME",) if year < 2000 else ("AIME I", "AIME II")
    if variant not in variants:
        raise ValueError("Invalid AIME exam variant")
    return f"{year}:{variant.lower().replace(' ', '-')}:{number:02d}"


def aime_position_band(number: int) -> str:
    return ("1-5", "6-10", "11-15")[(number - 1) // 5]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _olymmath_id(index: int) -> str:
    return f"OlymMATH-HARD-{index}-EN"


def prepare_olymmath(output: Path, audit: Path) -> None:
    """Freeze the reviewed proposal against the local pinned source and audit."""
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    source = OLYMMATH_SOURCE
    snapshot = audit / OLYMMATH_FILENAME
    if _sha256(snapshot) != OLYMMATH_SHA256:
        raise ValueError("OlymMATH source hash differs from the approved snapshot")
    for filename, expected in OLYMMATH_AUDIT_HASHES.items():
        if _sha256(audit / filename) != expected:
            raise ValueError(f"OlymMATH audit hash differs for {filename}")
    metadata = json.loads((audit / "source-metadata.json").read_bytes())
    expected_source = (source.dataset, source.config, source.split, source.revision,
                       f"data/{OLYMMATH_FILENAME}", OLYMMATH_SHA256)
    if tuple(metadata.get(k) for k in ("repository", "configuration", "split", "revision", "source_file", "sha256")) != expected_source:
        raise ValueError("OlymMATH source metadata disagrees with the pinned revision or file")
    summary = json.loads((audit / "audit-summary.json").read_bytes())
    proposal = json.loads((audit / "proposed-development.json").read_bytes())
    compatibility = json.loads((audit / "answer-compatibility.json").read_bytes())
    if any(record.get("source_sha256") != OLYMMATH_SHA256 for record in (summary, proposal, compatibility)):
        raise ValueError("OlymMATH audit reports refer to a different source")
    if any(record.get("source_revision") != source.revision for record in (summary, proposal)):
        raise ValueError("OlymMATH audit reports refer to a different revision")
    raw = list(iter_jsonl(snapshot))
    eligible = set(summary["eligible_ids"])
    if (
        len(raw) != 100 or len(eligible) != 90 or len(summary["eligible_ids"]) != len(eligible)
        or eligible & set(summary["excluded_ids"])
        or eligible | set(summary["excluded_ids"]) != {_olymmath_id(i) for i in range(len(raw))}
    ):
        raise ValueError("OlymMATH audit must partition the 100 rows into 90 eligible and 10 excluded")

    groups = defaultdict(list)
    for index, row in enumerate(raw):
        if _text(row, "unique_id") != _olymmath_id(index) or _text(row, "subject") not in OLYMMATH_SUBJECTS:
            raise ValueError(f"Invalid OlymMATH ID or subject at source row {index}")
        if row["unique_id"] in eligible:
            groups[row["subject"]].append(index)
    count = len(OLYMMATH_APPROVED_ROWS)
    allocation = {s: (count * len(indices)) // len(eligible) for s, indices in groups.items()}
    order = sorted(groups, key=lambda s: (-(count * len(groups[s]) % len(eligible)), s))
    for subject in order[:count - sum(allocation.values())]:
        allocation[subject] += 1
    rng = Random(42)
    selected = sorted(i for s in sorted(groups) for i in rng.sample(groups[s], allocation[s]))
    proposed_rows = [{"id": _olymmath_id(i), "subject": raw[i]["subject"], "source_row": i} for i in selected]
    if (
        tuple(selected) != OLYMMATH_APPROVED_ROWS or proposal["selected"] != proposed_rows
        or proposal["seed"] != 42 or proposal["sample_counts"] != allocation
        or proposal["eligible_counts"] != {s: len(indices) for s, indices in groups.items()}
    ):
        raise ValueError("OlymMATH seed-42 sample differs from the approved eligible rows")
    by_answer_id = {item["id"]: item for item in compatibility["answers"]}
    questions = []
    for index in selected:
        row = raw[index]
        example = row["unique_id"]
        answer = _text(row, "answer")
        checked = by_answer_id.get(example, {})
        representation = checked.get("representation")
        if (
            checked.get("answer") != answer or checked.get("subject") != row["subject"]
            or checked.get("parse_status") != "parsed" or checked.get("self_equivalence") != "equivalent"
            or checked.get("answer_format") != "expression" or representation not in OLYMMATH_SCALAR_TYPES
        ):
            raise ValueError(f"OlymMATH row {example} lacks a compatible scalar reference audit")
        questions.append(Question(
            question_id=f"{source.benchmark}:{example}", benchmark=source.benchmark, question_text=_text(row, "problem"),
            reference_answer=answer, source_dataset=source.dataset, source_config=source.config, source_split=source.split,
            source_example_id=example, source_revision=source.revision, source_row_index=index,
            metadata={"subject": row["subject"], "evaluation_representation": representation},
        ))
    _write_subset(output, questions, {
        "schema_version": 1, "seed": 42, "questions_per_benchmark": count,
        "source_file": expected_source[-2], "source_sha256": OLYMMATH_SHA256, "audit_sha256": OLYMMATH_AUDIT_HASHES,
        "eligible_question_count": len(eligible), "sampling": proposal["sampling"], "subject_allocation": allocation,
        "python_version": platform.python_version(), "sources": [_source_manifest(source, raw, questions)],
        "known_template_groups": [{"source_rows": [38, 54], "source_example_ids": [_olymmath_id(i) for i in (38, 54)]}],
        "held_out_policy": {"allocated": False, "allow_known_template_groups_across_splits": False,
                            "preferred_max_test_representatives_per_known_group": 1},
    }, record_content_hash=True)


def validate_olymmath_subset(metadata: dict, questions: list[dict], questions_sha256: str) -> None:
    source = OLYMMATH_SOURCE
    provenance = {"source_dataset": source.dataset, "source_config": source.config, "source_split": source.split,
                  "source_revision": source.revision}
    source_metadata = metadata["sources"][0]
    if (
        metadata.get("source_sha256") != OLYMMATH_SHA256 or metadata.get("audit_sha256") != OLYMMATH_AUDIT_HASHES
        or metadata.get("questions_sha256") != questions_sha256 or metadata.get("seed") != 42
        or tuple(q["source_row_index"] for q in questions) != OLYMMATH_APPROVED_ROWS
        or any(source_metadata.get(field) != value for field, value in asdict(source).items())
        or Counter(q["metadata"]["subject"] for q in questions) != metadata.get("subject_allocation")
    ):
        raise ValueError("OlymMATH subset differs from the approved source, audit or sample")
    for q, selected in zip(questions, source_metadata["selected"], strict=True):
        example = _olymmath_id(q["source_row_index"])
        if (
            q["question_id"] != f"{source.benchmark}:{example}" or q["source_example_id"] != example
            or selected["source_row_index"] != q["source_row_index"] or selected["source_example_id"] != example
            or any(q.get(field) != value for field, value in provenance.items())
            or q["metadata"]["evaluation_representation"] not in OLYMMATH_SCALAR_TYPES
        ):
            raise ValueError("OlymMATH row provenance or reference representation differs from the manifest")


def prepare_aime(
    output: Path, audit: Path, load_from_disk: Callable[..., Sequence[Mapping[str, object]]], *,
    development_root: Path, datasets_version: str, previous_aime: Path | None = None,
    proposal: Path | None = None,
) -> None:
    """Sample from the frozen conservative audit decisions against the verified snapshot."""
    if output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    summary_path, flags_path = audit / "summary.json", audit / "flagged-rows.jsonl"
    summary = json.loads(summary_path.read_bytes())
    source = AIME_SOURCE
    audited_source = summary["source"]
    if (audited_source["repository"], audited_source["configuration"], audited_source["split"], audited_source["revision"]) != (
        source.dataset, source.config, source.split, source.revision,
    ):
        raise ValueError("AIME audit source differs from the pinned source")
    provenance = summary["source_provenance"]
    snapshot = audit / "source"
    snapshot_hashes = {path.name: _sha256(path) for path in snapshot.glob("*.arrow")}
    if not snapshot_hashes or snapshot_hashes != provenance["local_arrow_sha256"]:
        raise ValueError("AIME Arrow snapshot hashes differ from the audit")
    rows = load_from_disk(str(snapshot))
    if len(rows) != audited_source["rows"]:
        raise ValueError("AIME snapshot row count differs from the audit")

    previous_texts = set()
    for name in ("seed-42", MATH_LEVEL5_SUBSET.name):
        path = development_root / name / "questions.jsonl"
        prior = list(iter_jsonl(path))
        if {"row_count": len(prior), "questions_sha256": _sha256(path)} != summary["development_inputs"][name]:
            raise ValueError(f"Prior development subset differs from the audit: {name}")
        previous_texts.update(" ".join(question["question_text"].split()) for question in prior)

    flags = {}
    for record in iter_jsonl(flags_path):
        i = record["row_index"]
        if type(i) is not int or not 0 <= i < len(rows) or i in flags:
            raise ValueError("Invalid or duplicate row index in AIME audit decisions")
        flags[i] = record
    pool = {band: [] for band in AIME_ALLOCATION}
    excluded = {}
    seen_ids = set()
    for i, row in enumerate(rows):
        year, variant, number = row["year"], row["part"], row["index"]
        question_id = f"aime:{aime_example_id(year, variant, number)}"
        if question_id in seen_ids:
            raise ValueError(f"Duplicate AIME ID in pinned snapshot: {question_id}")
        seen_ids.add(question_id)
        record = flags.get(i)
        if record and record["competition_id"] != f"{year} {variant} #{number}":
            raise ValueError(f"AIME audit decision identifies a different row: {i}")
        reasons = record["conservative_text_only"]["excluded_by"] if record else []
        if record and record["conservative_text_only"]["eligible"] != (not reasons):
            raise ValueError(f"AIME audit decision disagrees with its exclusion reasons: {question_id}")
        overlaps = " ".join(row["problem"].split()) in previous_texts
        if overlaps != ("no_normalized_development_overlap" in reasons):
            raise ValueError(f"AIME overlap with prior development differs from the audit: {question_id}")
        if reasons:
            excluded[question_id] = reasons
        else:
            pool[aime_position_band(number)].append(i)

    counts = {band: len(indices) for band, indices in pool.items()}
    audited_counts = {band.replace("–", "-"): count for band, count in summary["distributions"]["conservative_text_only"]["band"].items()}
    expected_total = sum(AIME_ELIGIBLE.values())
    if (
        counts != AIME_ELIGIBLE or counts != audited_counts
        or summary["eligibility_profiles"]["conservative_text_only"]["eligible_rows"] != expected_total
    ):
        raise ValueError(f"AIME eligible pool did not reproduce the audited {expected_total} rows: {counts}")

    seed = 42
    rng = Random(seed)
    original = {band: rng.sample(pool[band], count) for band, count in AIME_ALLOCATION.items()}
    selected = sorted(i for indices in original.values() for i in indices)
    carried = {}
    extension = {}
    allocation = AIME_ALLOCATION
    sampling = ("One Python Random(42).sample without replacement per band, in order 1-5, 6-10, 11-15. "
                "Candidates within each band are in pinned snapshot row order. Output is sorted by source row index.")
    if previous_aime is not None:
        prior_path = previous_aime / "questions.jsonl"
        prior_manifest_path = previous_aime / "manifest.json"
        prior_manifest = json.loads(prior_manifest_path.read_bytes())
        prior = list(iter_jsonl(prior_path))
        prior_source = prior_manifest["sources"][0]
        if (
            len(prior) != len(selected)
            or [row["source_row_index"] for row in prior] != selected
            or prior_manifest["audit"]["summary_sha256"] != _sha256(summary_path)
            or prior_manifest["audit"]["flagged_rows_sha256"] != _sha256(flags_path)
            or any(prior_source.get(key) != value for key, value in asdict(source).items())
            or [item["question_id"] for item in prior_source["selected"]] != [row["question_id"] for row in prior]
        ):
            raise ValueError("Previous AIME subset does not match the original audited selection")
        carried = {row["source_row_index"]: row for row in prior if row["source_row_index"] in original["11-15"]}
        remaining = [index for index in pool["11-15"] if index not in carried]
        selected = sorted([*carried, *Random(seed).sample(remaining, 40)])
        allocation = AIME_LATE_ALLOCATION
        sampling = ("Keep the 10 original AIME positions 11-15. From the remaining eligible positions 11-15 in "
                    "ascending pinned source row order, draw 40 with one fresh Python Random(42).sample call "
                    "without replacement. Output is sorted by source row index.")
        extension = {
            "previous_aime": {"manifest_sha256": _sha256(prior_manifest_path), "questions_sha256": _sha256(prior_path)},
            "additional_sampling_pool_size": len(remaining),
        }
    retained_proposal = {}
    if proposal is not None:
        if previous_aime is None:
            raise ValueError("An AIME eligibility amendment requires the late-position proposal")
        amendment_path = audit / AIME_AMENDMENT
        amendment = json.loads(amendment_path.read_bytes())
        proposal_identity = {f"{name}_sha256": _sha256(proposal / filename) for name, filename in (
            ("manifest", "manifest.json"), ("questions", "questions.jsonl"), ("validation", "validation.json"),
        )}
        if (
            amendment["schema_version"] != 2 or amendment["source_revision"] != source.revision
            or amendment["frozen_audit"] != {"summary_sha256": _sha256(summary_path),
                                             "flagged_rows_sha256": _sha256(flags_path)}
            or amendment["proposal"] != proposal_identity
        ):
            raise ValueError("AIME eligibility amendment disagrees with the pinned audit or proposal")
        proposed = {q["source_row_index"]: q for q in iter_jsonl(proposal / "questions.jsonl")}
        exclusion = amendment["exclusion"]
        omitted = exclusion["source_row_index"]
        if (
            list(proposed) != selected or omitted not in proposed or omitted in carried
            or proposed[omitted]["question_id"] != exclusion["question_id"]
        ):
            raise ValueError("AIME exclusion or proposal disagrees with the original late-position draw")
        pool["11-15"].remove(omitted)
        counts["11-15"] = len(pool["11-15"])
        expected_total = sum(counts.values())
        if counts != AIME_AMENDED_ELIGIBLE:
            raise ValueError("AIME amendment did not reproduce the expected eligible counts")
        excluded[exclusion["question_id"]] = ["nonempty_single_coherent_statement"]
        retained_proposal = {i: q for i, q in proposed.items() if i != omitted}
        replacement_pool = [i for i in pool["11-15"] if i not in retained_proposal]
        replacement_index, = Random(seed).sample(replacement_pool, 1)
        replacement = rows[replacement_index]
        replacement_id = "aime:" + aime_example_id(replacement["year"], replacement["part"], replacement["index"])
        verification = amendment["replacement_verification"]
        if (
            replacement_id != verification["question_id"] or replacement_index != verification["source_row_index"]
            or hashlib.sha256(replacement["problem"].encode("utf-8")).hexdigest() != verification["statement_sha256"]
            or replacement["answer"] != verification["published_answer"]
        ):
            raise ValueError(f"Deterministic AIME replacement lacks matching source verification: {replacement_id}")
        selected = sorted([*retained_proposal, replacement_index])
        sampling += (" Amendment v2 retains 49, then draws one replacement with fresh Random(42).sample "
                     "from remaining eligible late rows in ascending source order. Output is sorted by source index.")
        extension.update({
            "eligibility_amendment": {"filename": AIME_AMENDMENT, "sha256": _sha256(amendment_path), **amendment},
            "original_proposal": {**proposal_identity, "question_ids": [q["question_id"] for q in proposed.values()]},
            "replacement_sampling_pool_size": len(replacement_pool),
            "replacement_question_id": replacement_id,
        })
    questions = []
    issues = {}
    visual_flags = {"asymptote", "external_media_markup", "visual_reference_cue", "url_in_problem"}
    for i in selected:
        row = rows[i]
        year, variant, number = row["year"], row["part"], row["index"]
        example_id = aime_example_id(year, variant, number)
        question_id = f"aime:{example_id}"
        review = []
        if not row["problem"].strip():
            review.append("empty problem statement")
        if previous_aime is not None and re.search(r"\bsatisf(?:y|ies)\s+(?:If|Find|What)\b", row["problem"]):
            review.append("statement appears to omit a defining condition after 'satisfy'")
        if visual_flags.intersection(flags.get(i, {}).get("flags", ())):
            review.append("visual flags conflict with eligibility")
        answer = row["answer"]
        if type(answer) is not int or not 0 <= answer <= 999 or row["all_answers"] != [answer]:
            review.append("reference is not a single consistent integer in 0–999")
        if review:
            issues[question_id] = review
        question = Question(
            question_id=question_id, benchmark=source.benchmark, question_text=row["problem"],
            reference_answer=str(answer), source_dataset=source.dataset, source_config=source.config,
            source_split=source.split, source_example_id=example_id, source_revision=source.revision, source_row_index=i,
            metadata={"year": year, "exam_variant": variant, "problem_number": number,
                      "difficulty_band": aime_position_band(number)},
        )
        if i in carried and asdict(question) != carried[i]:
            raise ValueError(f"Carried AIME question differs from the pinned source: {question_id}")
        if i in retained_proposal and asdict(question) != retained_proposal[i]:
            raise ValueError(f"Retained AIME proposal record differs from the pinned source: {question_id}")
        questions.append(question)

    if proposal is not None and issues:
        raise ValueError(f"Corrected AIME sample still has validation issues: {', '.join(issues)}")
    if carried:
        extension["previous_aime"]["retained_question_ids"] = [
            q.question_id for q in questions if q.source_row_index in carried
        ]
        extension["new_question_ids"] = [q.question_id for q in questions if q.source_row_index not in carried]
    _write_subset(output, questions, {
        "schema_version": 1, "seed": seed, "questions_per_benchmark": len(questions),
        "eligibility_policy": "conservative_text_only", "eligible_question_count": expected_total,
        "eligible_band_counts": counts, "band_allocation": allocation, "sampling": sampling,
        "audit": {"summary_sha256": _sha256(summary_path), "flagged_rows_sha256": _sha256(flags_path),
                  "source_provenance": provenance, "audit_software": audited_source["software"],
                  "development_inputs": summary["development_inputs"]},
        "excluded_question_ids": excluded, "selected_validation_issues": issues,
        "python_version": platform.python_version(), "datasets_version": datasets_version,
        "sources": [_source_manifest(source, rows, questions)],
        **extension,
    })
