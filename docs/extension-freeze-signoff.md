# Extension freeze sign-off

**Approval record (2026-12-17).** The core author has formally approved the extension freeze
block at commit `484ddba96156b10f133e3f67c96aece5ccdf4bf6` on branch
`extension/local-verifiers` as the frozen version, and has approved unsealing the sanitized
held-out package for the blind evaluation.

| Field | Value |
|---|---|
| Approved commit | `484ddba96156b10f133e3f67c96aece5ccdf4bf6` |
| Branch | `extension/local-verifiers` |
| Approval date | 2026-12-17 |
| Approver | core author |
| Frozen block | `docs/extension-freeze.md` at `484ddba` (content unchanged by this sign-off) |
| Held-out unseal | approved by the core author on 2026-12-17; archive sha256 `cf22a9ac0416a2e98f4db6cbadadcb27dcaa5a0b9ad9a74914defc8e79cff720` |

This file records the approval only. It does not modify `docs/extension-freeze.md`, the frozen
rule, thresholds, configurations, or the main method.

## Frozen file hashes (54 rows, copied from `docs/extension-freeze.md` §9)

Hash convention (2026-12-17): Git-tracked files are hashed on the raw bytes of
`git cat-file blob 484ddba96156b10f133e3f67c96aece5ccdf4bf6:<path>` (no CRLF conversion, no LF
normalization); local-only `artifacts/` files (gitignored) are hashed on disk bytes. At the
approved commit the table has 54 rows: 37 Git-tracked rows (blob bytes) and 17 local-only
artifact rows (disk bytes). All 54 rows were verified against the approved commit and disk on
2026-12-17 (0 mismatches).

| File | bytes | SHA-256 |
|---|---:|---|
| `scripts/phase3_gate_per_benchmark.py` | 24110 | `7f632bf993a6cbd677d8c824a768fadb55684b061761c7aff3a6600e87d81d1e` |
| `scripts/phase3_gate_tau.py` | 14391 | `7be93bdb1c182d8f4defb8b98ba8a02ed86cf835dad815c78989f8373c1bd92a` |
| `scripts/phase2_n10_b.py` | 14099 | `eda5a14d2e27dd9b97ef30f2f60d1d1ca13f06e676b549ce409d2ce7e9bfd4eb` |
| `scripts/phase2_n10_extras.py` | 13431 | `ace9aa72884cc7c150f4626e3f16eb2f92fc3ff5c5066aa22dc3bcd7976dbf95` |
| `scripts/phase2_buckets.py` | 46102 | `6bb485b09f5b286a0553970d185458da00cd1a2c9a446b48ddbc994c2e3a5891` |
| `scripts/v3_combos_symbolic.py` | 6406 | `42541813164ea0123f9b84f2c8652a7e84a7bf5fc66617e8f4c2353a0e6b6495` |
| `scripts/v4_combos.py` | 4546 | `ee9069cc3ffe2b4cf2717134856cf4b61e04c6555c317a5147887ee1d631b20a` |
| `scripts/phase3_gate_tau_v1v2_candidate.py` | 28581 | `3140741083a42891fc0ddd080266aeb06473195d34409dd0ddb12b1cb860bb85` |
| `scripts/phase3_gate_confidence.py` | 27304 | `0d87a97e67d95cc630bbcc6514da124c2ed478268005e8ff1d0057be3143b26d` |
| `scripts/phase3_gate_confidence_per_benchmark.py` | 26532 | `fd440511a48869f8a408b1d229d57e69b88ad398f45c2d93bb6649f7188add62` |
| `scripts/export_scores.py` | 11405 | `1071be9708660ad36454acde481604740babf9f8aafb8e218b16ef969f00b989` |
| `scripts/build_extension_packet.py` | 2181 | `7a8499d7b9fad455d3a6278459f3a53b3910789fa4945fae1b93f54ecdb3f2df` |
| `scripts/build_extension_pool.py` | 10566 | `bae2b1b41de509a3134614c799f1b3e5a870b6164a265399eea400d83c466e6c` |
| `scripts/run_extension_generation.py` | 5757 | `f12299538f8ed5a2716d1149f8f5a6b6660b55d206d2e5fc98522922e0d323c5` |
| `scripts/run_extension_m2.py` | 2840 | `2019b9e561391e526a930b41f2c126dc7b2b3d5a917561cfd4015a12a008fc04` |
| `scripts/run_extension_scores.py` | 5898 | `418cdb3c282cd3d4063423476422e8abc40c813f2aefee4f1100c136ec3861a5` |
| `scripts/derive_v4_min_exports.py` | 4629 | `82353735a03a58e66c068854bee6aa6ae57ec2a63cad5c68891012c509875284` |
| `scripts/report_gate_calls.py` | 10013 | `bf5be9d4e7dd012e4fcf53a7cedc096cf46b695cbc4d5377d92aac87f675f9b0` |
| `src/tts/v3_orm.py` | 7442 | `53b779a6c8ee2f69ae4b40d192ce8fe34f9ae97000258dc7ef128497836de211` |
| `src/tts/v4_prm.py` | 10466 | `bce565dc4e65e778eccfee64c4a0155b7f8e9eb3f459613a4e6a8eb8cdfbf04b` |
| `src/tts/answer_evaluation.py` | 17528 | `3b021619cc47dcc1fbe15f9e1f5f818ff4a760fcec528c0b38b82a6f08db1298` |
| `src/tts/pilot_evaluation.py` | 13025 | `1dee5dfab7adc8a95ac1db2b0d800d13f1dbe679f9de22dfc0cfe49e83a3e7bc` |
| `src/tts/extension_pool.py` | 20835 | `7e617a6a95a62957106ae83e0a607466cb14f0e9f7a6109dd1d9b112778ac204` |
| `src/tts/extension_scores.py` | 10456 | `2fce1068c0aa8c0752378667188405d4c82c4645ce04fb39e1ab63a8c778a724` |
| `src/tts/extension_m2.py` | 4523 | `38baf8e2725d42b5bcb7c3623696f2f84727a6d8dd1de3a75ecfd3103e6aced1` |
| `configs/v3-orm-qwen3-0.6b.json` | 306 | `e849f1f6abee05a74f54817505208e161f30b0ae05e23943c10c4b9162984b74` |
| `configs/v3-orm-qwen3-1.7b.json` | 733 | `3124556dc75ddd70c42befc5f5124486e2cae1abc0ad20725ff1b7326b280f22` |
| `configs/v4-prm-sharp-step.json` | 931 | `6ff9efe475fde7c93de240bcd1fc775a8d32a27055219869fcc02e7ca4adbd60` |
| `tests/test_v4_prm.py` | 7919 | `d8dbabd792a047e7967738c632073d43b1910da6e39aff737777fb016b60614b` |
| `artifacts/extension-scores-n10-v4min/n10-aime-prm/scores.jsonl` | 498381 | `bcce406531cdb2833271ed24808acb36544626e00adc6e8d8b1c306515824de1` |
| `artifacts/extension-scores-n10-v4min/n10-aime-prm/manifest.json` | 2197 | `e3f54039c9144d86cfa315c422b33ce222ee6dce95b81447f867a1bb2ed1a6db` |
| `artifacts/extension-scores-n10-v4min/n10-olymmath-prm/scores.jsonl` | 295784 | `72b8e89147e03fe9ddb06dccbf5796d7d48361120e9790659f30f17f12be8810` |
| `artifacts/extension-scores-n10-v4min/n10-olymmath-prm/manifest.json` | 2215 | `085c42a416edc6deecdc3fb7482cd7f482c90451222eecc6c1d3757daa833cff` |
| `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b-v4min-v1v2candidate.json` | 81711 | `04bf4dea694272d41d5c272c9bbfe1479dfd8c12e5d162f6c7b5e3320c0b53ba` |
| `artifacts/extension-scores-n10/logs/gate-gonly-per-benchmark-b-v4min-v1v2candidate.md` | 9446 | `57328bd89e02897d58f73233dbd2a1ba0b9eed97b56b48905e754d82f2ef5b3d` |
| `artifacts/extension-scores-n10/logs/probe-v4-min-v1v2.json` | 12578 | `99524a909bdede4c756b5510e33794625401d98e015e4bfed0e547f5ac0d4755` |
| `artifacts/extension-scores-n10/phase2-b/gate-gonly-per-benchmark-b.json` | 32175 | `51d5aff40fc45b299f0411e5cc5d05c792d6508a095bf1d0ac7fff8127e1e0b4` |
| `artifacts/extension-scores-n10/phase2-b/phase2-n10-b.json` | 321672 | `7ec6cb391fc3afbd67dd032d9c0caf31eb219798789161ae197c34c30eca0f62` |
| `artifacts/extension-scores-n10/phase2-b/gate-tau-b.json` | 125737 | `80cfdf9c66502fb9863438f68d1984daca188c6fecdaa673ec6841aa78374319` |
| `artifacts/extension-scores-n10/phase2-b/gate-tau-v1v2-candidate-b.json` | 172048 | `32b7a32ceeaa88ad9675d060d273c406e58befc9cf44f19979cbf6ebbd3bc970` |
| `artifacts/extension-scores-n10/phase2-b/gate-confidence-b.json` | 150878 | `22d549bcaee5e269aa5e54d9bc2cf6c98559ae293d32cd9639bc2d6c1c49ec76` |
| `artifacts/extension-scores-n10/phase2-b/gate-confidence-per-benchmark-b.json` | 126271 | `b99b5e0de33a714a3c6fd29c4e6db9b30b5a7c44e148f8ca617acf9e82b3db0a` |
| `artifacts/extension-scores-n10/n10-aime-prm/scores.jsonl` | 498885 | `6f96994fb3cdbaa588ea1e726a0e25713913a9e58ce9fe66e3838fdae605dd09` |
| `artifacts/extension-scores-n10/n10-aime-prm/manifest.json` | 1721 | `17e110909131d4733a81e88e01f832aa69ef62838679c3a98a7e1cb7dfc4bb8d` |
| `artifacts/extension-scores-n10/n10-olymmath-prm/scores.jsonl` | 296074 | `a59240291b0aba9a9e44fd161903cca1523354c96dc7e372dcf55ab91f82c734` |
| `artifacts/extension-scores-n10/n10-olymmath-prm/manifest.json` | 1735 | `20426f91b7400a53010a4e18b83461af731853611b343f0372cbe240850435e2` |
| `docs/research-logs/2026-12-16-per-benchmark-gate-gonly.md` | 10234 | `0224c2fc0b31a2684ba10e56c33c81dc87b40701ea286ac1dc23abe2557752e5` |
| `docs/research-logs/2026-12-16-n10-strict-b-gate-tau.md` | 8247 | `f76c2446fe7f4f69e58098f77fb2a7656ce6d93bd4a3538de5e6508782607fac` |
| `docs/research-logs/2026-12-16-v1v2-gtau-candidate-recheck.md` | 8393 | `0e227c2cc101240a5694fa33e99f2af8857e0ed8a524754060b6f0f5e6702786` |
| `docs/research-logs/2026-12-16-v4-min-and-v1v2-candidate-wiring.md` | 10786 | `ad0b41e77bc6e9dd3a3f8b0bd07fe01ea3eaaea44fde7be05616a976a7ebdfba` |
| `docs/research-logs/2026-12-16-confidence-gate-gonly.md` | 9252 | `f35cc0fc4da3fb5dc61033416b3393b3f61b2eecdde28ccc90f3fab4fcf1113c` |
| `docs/research-logs/2026-12-16-confidence-gate-per-benchmark.md` | 10112 | `7654678c017a7bddd560b5bfaa6c0e8fd3da56239b56cddfd45681fc2a1fad9e` |
| `docs/research-logs/2026-12-16-freeze-preflight-and-heldout-protocol.md` | 7815 | `ac7339835765f24beb6dbfba2a09abee54fffefec398fc62e5853aa860e40a60` |
| `docs/research-logs/2026-12-17-hash-convention-eol-recheck.md` | 7461 | `17cb7051a88b2325b512a02fc710c4e3ee4160aa2ad8770dc3a546031036d9fd` |
