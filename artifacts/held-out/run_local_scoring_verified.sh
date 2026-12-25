#!/usr/bin/env bash
set -u
cd "D:/my_world/学习/NLP/a6"
export HF_HOME=E:/hf
export HF_HUB_CACHE=E:/hf/hub
export PYTHONPATH=src
PY=/e/a6-gpu/Scripts/python.exe
mkdir -p artifacts/held-out/local-scores artifacts/held-out/logs
for cohort in main repeat; do
  for bench in aime olymmath-hard; do
    packet="artifacts/held-out/packets-verified/$cohort/$bench"
    for spec in "orm:configs/v3-orm-qwen3-0.6b.json:orm-0.6b" "orm:configs/v3-orm-qwen3-1.7b.json:orm-1.7b" "prm:configs/v4-prm-sharp-step.json:prm"; do
      verifier="${spec%%:*}"; rest="${spec#*:}"; config="${rest%%:*}"; suffix="${rest##*:}"
      out="artifacts/held-out/local-scores/$cohort/$bench-$suffix"
      log="artifacts/held-out/logs/$cohort-$bench-$suffix.log"
      if [ -f "$out/scores.jsonl" ] && [ -f "$out/manifest.json" ]; then
        echo "SKIP existing $out $(date -u +%FT%TZ)" ; continue
      fi
      echo "START $(date -u +%FT%TZ) $cohort $bench $suffix"
      "$PY" scripts/export_scores.py --packet "$packet" --verifier "$verifier" --config "$config" --benchmark "$bench" --cohort "$cohort" --out "$out" > "$log" 2>&1
      rc=$?
      echo "DONE rc=$rc $(date -u +%FT%TZ) $out"
      if [ $rc -ne 0 ]; then echo "FAILED $out"; exit $rc; fi
    done
  done
done
echo "ALL_VERIFIED_SCORING_DONE $(date -u +%FT%TZ)"
