# A6 development artifact handoff

Use the published baseline at commit `d29ef0bed0d6b195659ad562f79302727f3445b0`. Extract the ZIP into the repository root so `artifacts/pilot-data/`, `artifacts/pilot-runs/`, `artifacts/refinement-runs/` and `artifacts/verifier-runs/` retain their paths. Use a clean checkout or verify existing files against `artifacts/teammate-handoff/manifest.json` before extraction. The manifest inventories every payload file, including this README, by SHA-256 and byte size. Keep the package in a private team share.

Set up the Python 3.12 environment using the repository README. Replay with the commands below from the repository root. They work from saved journals and need no API credentials. They write new evaluation directories, preserving the included snapshots. Timing and generated evaluation IDs can differ across installations and runs.

```powershell
$python = '.\.venv\Scripts\python.exe'
$aime = 'artifacts/pilot-runs/pilot-ac8fffa00b9f42cc9995e7dc398d02a4'
$olym = 'artifacts/pilot-runs/pilot-8498fa5f49ee4ff4b10a20151254a292'
$m2 = 'artifacts/refinement-runs/m2-ab2dffe7b8a049478d5bb918511a9c43'
$m2wide = 'artifacts/refinement-runs/m2-13cb5fb997c94bb19b74313c10d70d61'
$v1 = 'artifacts/verifier-runs/m3-v1-136ebcd32e2844af8a2054ad9e30318f'
$v2 = 'artifacts/verifier-runs/m3-v2-8a729918178249a4ace95beab2e57ca2'
& $python scripts/evaluate_pilot.py $aime
& $python scripts/evaluate_pilot.py $olym
& $python scripts/evaluate_m2.py $m2
& $python scripts/evaluate_m2.py $m2wide
& $python scripts/evaluate_m3.py $v1 --score-policy strict-v1
& $python scripts/evaluate_m3.py $v1 --score-policy conservative-v2
& $python scripts/evaluate_m3.py $v2 --score-policy process-json-v1
& $python scripts/evaluate_m3.py $v2 --score-policy process-json-v2
& $python scripts/export_pilot_agreement.py "$aime/evaluation-f2659d6ce0e94b9bb38ed55bfeba1cf6" artifacts/teammate-handoff/aime-agreement.csv
& $python scripts/export_pilot_agreement.py "$olym/evaluation-df4c13ac303843baa99c98bf44757232" artifacts/teammate-handoff/olymmath-agreement.csv
& $python scripts/compare_m2.py "$m2/evaluation-638a5740cda84437bbe911d4d94b4609" "$m2wide/evaluation-c1b5a62850784b12b0c3fd9bb35ee3b9" artifacts/teammate-handoff/m2-cap-comparison.json
```

For a new reference-free verifier, join `question_id` to the original subset `question_text` and use completed records in each generation run's `candidates.jsonl`. Preserve `candidate_id` and ascending `candidate_index`. V1/V2 `eligibility.jsonl` records the matched 20-question cohort's frozen reference-free eligibility. Keep development references, correctness, other method scores, and oracle results in separate evaluation inputs.

The ZIP includes the AIME Stage 8 snapshot for inspection and the final Stage 16 journal for replay. The 1,600-slot plan includes 800 untouched future-stage slots. Use only the 800 completed responses when analyzing the live candidate pool. The OlymMATH run contains 80 completed responses. Upstream benchmark dumps and audit caches are outside this handoff. The subset manifests retain revisions, provenance, selection metadata and content hashes. Rebuilding the frozen subsets from upstream would require separate inputs.
