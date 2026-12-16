"""Extension V1/V2 prompted scoring at N = 10, on the frozen prompts and policies.

Reuses the core verifier machinery unchanged: ``m3.create_m3``, ``m3.load_m3``, ``m3.verify_run`` and
``m3.read_verifications`` are called with an explicit configuration and explicit source inputs, so no
core default is altered and the existing M3 runs stay untouched.
"""

import json
from pathlib import Path

from . import m3, m3_process
from .extension_pool import N, covered_question_ids, scoring_plan
from .pilot_run import _digest, _json_bytes
from .jsonl import iter_jsonl

SCORES_ROOT = Path("artifacts/extension-verifier-runs")
V1_POLICY = m3.CORRECTED_SCORE_POLICY
V2_POLICY = m3_process.CORRECTED_POLICY


def v1_configuration() -> dict:
    base = m3.configuration()
    return {
        **base, "cohort": "extension-n10", "pool_size": N, "budgets": list(range(1, N + 1)),
        "score_policy": V1_POLICY, "baseline_parser_policy": m3.STRICT_SCORE_POLICY,
    }


def v2_configuration() -> dict:
    base = m3.process_configuration()
    return {
        **base, "cohort": "extension-n10", "pool_size": N, "budgets": list(range(1, N + 1)),
        "score_extraction_policy": V2_POLICY, "baseline_parser_policy": m3_process.POLICY,
    }


def configuration(method: str) -> dict:
    if method == "M3-V1":
        return v1_configuration()
    if method == "M3-V2":
        return v2_configuration()
    raise ValueError(f"Unknown prompted verifier {method}")


def policy(method: str) -> str:
    return V1_POLICY if method == "M3-V1" else V2_POLICY


def build_inputs(pool: dict) -> tuple[list[dict], dict]:
    """One slot record per new candidate, in the order the scoring plan fixes."""
    plan = scoring_plan(pool["questions"])
    by_question = {question_id: {row["candidate_index"]: row for row in rows}
                   for question_id, rows in pool["candidates"].items()}
    slots, originals = [], {}
    for item in plan:
        candidate = by_question[item["question_id"]][item["candidate_index"]]
        row, attempts = pool["originals"][candidate["candidate_id"]]
        response = attempts[-1]["response"] or {}
        slots.append({
            "question_id": candidate["question_id"], "benchmark": candidate["benchmark"],
            "candidate_id": candidate["candidate_id"], "candidate_index": candidate["candidate_index"],
            "source_run": pool["candidate_run"][candidate["candidate_id"]],
            "generation_request_id": candidate["request_id"],
            "generation_response_id": response.get("provider_response_id"),
            "generation_attempt_ids": [attempt["attempt_id"] for attempt in attempts],
            "generation_attempts_sha256": _digest(_json_bytes(attempts)),
        })
        originals[candidate["candidate_id"]] = (row, attempts)
    return slots, originals


def sources_for(pool: dict, method: str) -> dict:
    return {
        "cohort": "extension-n10", "method": method, "n": N,
        "pool": pool["sources"]["pool"], "generation_runs": pool["sources"]["generation_runs"],
        "covered_question_ids": covered_question_ids(),
        "score_policy": policy(method),
    }


def prepare(pool: dict, method: str, *, v1_run: Path | None = None) -> dict:
    """Everything create_m3 needs, including the eligibility frozen at creation time.

    Eligibility is parsed once, at creation, and then read back from the run's own ``eligibility.jsonl``.
    Re-parsing it on every load would let a bounded symbolic parse that timed out on one pass and
    succeeded on the next change the frozen plan, which is exactly the kind of drift the plan hash
    exists to catch.

    V2 reuses V1's frozen eligibility, as the core M3-V2 run does: the two prompted verifiers must be
    compared on identical slots, so V2 must not re-derive the set.
    """
    slots, originals = build_inputs(pool)
    sources = sources_for(pool, method)
    if method == "M3-V2":
        if v1_run is None:
            raise ValueError("V2 reuses V1's frozen eligibility; pass the V1 run")
        eligibility = list(iter_jsonl(Path(v1_run) / "eligibility.jsonl"))
        sources = {**sources, "frozen_v1_pool": {
            "run_id": Path(v1_run).name,
            "manifest_sha256": _digest((Path(v1_run) / "manifest.json").read_bytes()),
            "eligibility_sha256": _digest((Path(v1_run) / "eligibility.jsonl").read_bytes()),
        }}
    else:
        eligibility = m3.assess_eligibility(pool["questions"], originals)
    return {
        "config": configuration(method), "sources": sources,
        "questions": pool["questions"], "slots": slots, "originals": originals,
        "eligibility": eligibility,
    }


def create_run(prepared: dict, *, run_id: str | None = None) -> Path:
    return m3.create_m3(SCORES_ROOT, prepared["config"], prepared["sources"], prepared["slots"],
                        prepared["eligibility"], run_id=run_id)


def loader(path: Path, pool: dict):
    """Validate a saved run against the pool and against the eligibility it froze itself."""
    manifest = json.loads((path / "manifest.json").read_bytes())
    method = manifest["config"]["method"]
    slots, originals = build_inputs(pool)
    eligibility = list(iter_jsonl(path / "eligibility.jsonl"))
    sources = sources_for(pool, method)
    if "frozen_v1_pool" in manifest["sources"]:
        sources = {**sources, "frozen_v1_pool": manifest["sources"]["frozen_v1_pool"]}
    return lambda target: m3.load_m3(
        target, expected_config=configuration(method),
        source=(sources, pool["questions"], slots, originals, eligibility),
    )


def export_scores(path: Path, pool: dict, out: Path) -> list[dict]:
    """Write the reference-free score export in the development package's schema."""
    manifest, plan, questions, originals, eligibility = loader(path, pool)(path)
    by_candidate = {row["candidate_id"]: row for row in eligibility}
    verified, attempts = m3.read_verifications(path, manifest, plan, questions, originals,
                                               score_policy=policy(manifest["config"]["method"]))
    rows = []
    for item in plan:
        candidate_id = item["candidate_id"]
        candidate, candidate_attempts = originals[candidate_id]
        base = {
            "candidate_id": candidate_id, "question_id": item["question_id"],
            "candidate_index": item["candidate_index"], "benchmark": item["benchmark"],
            "generation_run_id": Path(item["source_run"]).name,
            "execution_status": candidate["execution_status"], "finish_reason": candidate["finish_reason"],
            "extraction_status": by_candidate[candidate_id]["extraction_status"],
            "parse_status": item["source_parse_status"],
            "verifier_request_id": item["request_id"] if item["eligible"] else None,
            "verifier_response_id": None, "verifier_execution_status": None, "verifier_finish_reason": None,
            "score_policy": policy(manifest["config"]["method"]),
            "baseline_parser_policy": manifest["config"]["baseline_parser_policy"],
        }
        if not item["eligible"]:
            rows.append({**base, "score_status": "ineligible", "score_available": False, "raw_score": None})
            continue
        row = verified.get(candidate_id, {})
        records = attempts.get(item["request_id"], [])
        verifier_response = (records[-1]["response"] or {}) if records else {}
        status = row.get("execution_status")
        score = row.get("score")
        record = {
            **base, "verifier_response_id": verifier_response.get("provider_response_id"),
            "verifier_execution_status": status, "verifier_finish_reason": row.get("finish_reason"),
            "score_status": row.get("score_status", status), "score_available": score is not None,
            "raw_score": score,
        }
        if manifest["config"]["method"] == "M3-V2" and score is not None:
            steps = row.get("steps") or []
            aggregates = m3_process.aggregate_process(steps, row["completeness_score"])
            record.update(
                steps=steps, completeness_score=row.get("completeness_score"),
                aggregate_scores=m3_process.display_scores(aggregates),
                original_process_status=row.get("original_process_status"),
                corrected_process_status=row.get("corrected_process_status"),
                inferred_step_indices=row.get("inferred_step_indices", False),
                description_length_violation=row.get("description_length_violation", False),
                markdown_fence=row.get("markdown_fence", False),
                recovery_reasons=row.get("recovery_reasons", []),
            )
        else:
            record.update({
                "strict_score_status": row.get("strict_score_status"),
                "strict_score": row.get("strict_score"),
                "strict_protocol_compliant": row.get("strict_protocol_compliant"),
                "corrected_score_status": row.get("corrected_score_status"),
                "recovery_reason": row.get("recovery_reason"),
                "duplicate_score_marker": row.get("duplicate_score_marker"),
                "markdown_score_marker": row.get("markdown_score_marker"),
                "extra_final_answer_suffix": row.get("extra_final_answer_suffix"),
                "final_answer_marker_count": row.get("final_answer_marker_count"),
            })
        rows.append(record)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")
    manifest_out = {
        "run_id": path.name, "method": manifest["config"]["method"], "cohort": "extension-n10", "n": N,
        "score_policy": policy(manifest["config"]["method"]), "config_id": manifest["config_id"],
        "pool": manifest["sources"]["pool"], "rows": len(rows),
        "scored": sum(1 for row in rows if row["score_available"]),
        "ineligible": sum(1 for row in rows if row["score_status"] == "ineligible"),
        "failed": sum(1 for row in rows if row["score_status"] not in ("ineligible", "scored")),
        "scores_sha256": _digest(out.read_bytes()),
    }
    (out.parent / "manifest.json").write_bytes(
        json.dumps(manifest_out, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8") + b"\n")
    return rows
