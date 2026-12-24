# Data and model provenance

## Acquiring the evaluated sources

The aggregate workflow uses the committed tables alone. For an authorized data audit, open each dataset link below, select its exact revision under Files and versions, and obtain the files in an access-controlled location outside Git. For AIME use the original training Parquet file `data/train-00000-of-00001.parquet`. For OlymMATH use `data/OlymMATH-EN-HARD.jsonl` in the English hard subset. Check the revision, split and file digest against the authorized audit metadata before using a snapshot.

| Source | Evaluated revision | Release treatment |
| --- | --- | --- |
| [Pandores AIME 1983–2025](https://huggingface.co/datasets/Pandores/aime-1983-2025), `default/train` | `8836c8d579b5b303336c0ce12b91288ee2a8b0cf` | The pinned metadata specifies no redistribution license. The card attributes the collection to the AoPS Wiki. The contest statements, keys and community solutions require a separate rights review before redistribution. |
| [RUC-AIBOX OlymMATH](https://huggingface.co/datasets/RUC-AIBOX/OlymMATH), English `en-hard/test` | `b30d1a2812371c1675d3f1ea28b9026a3b0b4eea` | The dataset card and official repository declare MIT. Preserve applicable copyright and permission notices with covered copies. Item-level rights for problems sourced from print were not independently verified. |

The results bundle contains aggregate measurements only. The project screened both benchmarks for statement integrity, compatible reference formats, overlap and known question families. Held-out AIME uses problems 11–15. OlymMATH-Hard is restricted to compatible scalar references. The repeat reuses held-out question identities with independent candidate generation. Reference material and full data provenance records are kept separately in the private experiment store. Overlap checks cannot rule out exposure during model pretraining. [AoPS terms](https://artofproblemsolving.com/company/tos) · [OlymMATH license](https://github.com/RUCAIBox/OlymMATH/blob/main/LICENSE) · [OlymMATH paper](https://arxiv.org/html/2503.21380v3)

## Reconstructing membership

[Pilot preparation](../scripts/prepare_pilot_data.py) uses [pinned sources and local audit decisions](../src/tts/pilot_data.py). Exact main and repeat membership requires the private audited snapshots, prior development exclusions, AIME eligibility amendment, manual statement and near-duplicate decisions, and family inventory. The historical preparation and verification files are under `artifacts/held-out/preparation/`. The frozen manifests and separate question and reference files are under `artifacts/held-out/data/`.

Each benchmark used a fresh Python random stream with seed 42 for main and 43 for the repeat subset. Sampling used increasing source-row order, uniform sampling without replacement for AIME and largest-remainder proportional subject allocation for OlymMATH-Hard. These seeds select questions from the reviewed pools. Downloading the upstream splits alone cannot recover those pools. Saved journals and scores are also required for [historical evaluation](reproduction.md#3-exact-historical-evaluation-with-restricted-inputs).

## Model access

The hosted inference identifier was `deepseek-flash`. Saved request metadata does not establish a provider weight revision. The local checkpoint identities and mirror fingerprint are in the [methodology note](methodology.md#local-verifiers-and-score-handling). Model weights and tokenizer caches are excluded from the results bundle. Model and dataset terms apply independently of any eventual license for the project source. [Skywork 0.6B](https://huggingface.co/Skywork/Skywork-Reward-V2-Qwen3-0.6B) · [Skywork 1.7B](https://huggingface.co/Skywork/Skywork-Reward-V2-Qwen3-1.7B) · [SHARP-Step](https://huggingface.co/ZaandaTeika/Qwen2.5-Math-1.5B-SHARP-Step)
