# Evaluated methodology

This implementation note clarifies the [approved extension freeze](extension-freeze.md) at `484ddba96156b10f133e3f67c96aece5ccdf4bf6`. The [blind runner](../scripts/run_heldout_blind.py) and [sign-off](extension-freeze-signoff.md) are available at the later integrated revision `873dd0eb56b8f999aef33a3b8ed78b91069c9832`. The historical submission pins the freeze. Its manifests do not independently identify the exact executable runner bytes. The saved predictions were evaluated and independently checked in the later full local replay.

## Core M1 and BCAV voting

The core evaluator requires a single `FINAL_ANSWER:` declaration on the last nonblank line. AIME uses exact rational normalization to an integer from 0 to 999. OlymMATH-Hard uses a single balanced LaTeX box and scalar validation. Core M1 walks the original prefix in order. A valid candidate joins the first group for which it is mathematically equivalent to **every** member. Symbolic comparison must agree in both directions. Nonparsed and truncated slots remain in the prefix and receive no vote. The largest group wins, with ties going to the earliest-created group and its first member. A prefix with no valid answer has no answer, and an unresolved comparison may leave selection unresolved. [Core extraction and comparison](../src/tts/answer_evaluation.py#L87) · [Core voter](../src/tts/pilot_evaluation.py#L62)

BCAV uses the first **ten original slots**. Each parsed candidate is grouped by the exact string `repr(parsed.value)`. AIME therefore retains normalized numeric grouping. Algebraically equivalent but textually different OlymMATH-Hard values can occupy different groups. Every nonparsed slot forms a distinct singleton. The largest group wins and ties favor its earliest original member. In an all-singleton tie, the code can return the earliest invalid placeholder, including when every slot is invalid. The delivered predictions contained no invalid placeholder picks. The historical blind parser reads extracted answer text and does not explicitly enforce the core completion-length and successful-extraction checks. Its delivered parse-status comparison against core metadata reported zero mismatches. [Blind parser](../scripts/run_heldout_blind.py#L121) · [Group construction](../scripts/run_heldout_blind.py#L441) · [BCAV voter](../scripts/v3_combos_symbolic.py#L80)

## Agreement and budget allocation

Let `n1` and `n2` be the two largest group sizes, including invalid singleton groups. Set `n2 = 0` when only one group exists. The agreement share is **`p1 = n1 / 10`**. Apply the following order:

| First satisfied condition | Category |
| --- | --- |
| `p1 = 1` | Unanimous |
| `n1 = n2` | Tie |
| `n1 - n2 = 1` | Near |
| Otherwise | Clear |

Only tie and near are eligible. For each benchmark independently within a cohort, order eligible questions by ascending `(p1, question_id)` and select the first `min(eligible, ceil(f * Q))` at each of the 5%, 10%, 30%, and 50% frozen caps. Here `Q` is the number of questions in the benchmark-cohort panel and `f` is the corresponding fraction. A selected question adopts a usable verifier choice. Otherwise it returns the BCAV vote, including fallback when a selected question has no usable score. A realized rate is the selected count divided by `Q`. Results use the agreement-only rule and all four caps. [Buckets](../scripts/phase2_buckets.py#L131) · [Allocation](../scripts/run_heldout_blind.py#L502) · [Selection and fallback](../scripts/run_heldout_blind.py#L580)

## Local verifiers and score handling

| Adapter | Frozen checkpoint |
| --- | --- |
| V3 0.6B | `Skywork/Skywork-Reward-V2-Qwen3-0.6B` at `8c14a4e9e6321deaf572544339b16b8d6bbe8886` |
| V3 1.7B | Local mirror of `Skywork/Skywork-Reward-V2-Qwen3-1.7B`. The recorded weights SHA-256 is `117da8e3a6c3e9c9b9b66e74d69373b8f186e7fe27be2d64e0bb18510c9a07d9`. A Hub revision was not recorded for the mirror. |
| V4 | `ZaandaTeika/Qwen2.5-Math-1.5B-SHARP-Step` at `0a13e2756ae08bfe09288704e85aed583ff4746d` |

V3 uses the checkpoint chat template with the problem as the user turn and the saved solution as the assistant turn, without a system prompt. The renderer removes an initial BOS string if present. Encoding uses `truncation=True` with an 8,192-token limit, and the adapter flags encodings at the limit. Truncation direction is inherited from the loaded tokenizer. The historical tokenizer side is not independently verified for both checkpoints. The score is the scalar logit `logits[0][0]`. [V3 adapter](../src/tts/v3_orm.py#L38)

V4 first tries at least two Markdown step headers matched by `(?m)^#{1,6}\s*Step\b`, preserving any nonempty lead-in. It then tries blank-line paragraphs, then numbered markers split by `\n(?=\s*\d+[.)]\s)`, and finally one block. The header and paragraph paths strip standalone hyphen separators. Each step is followed by `<extra_0>` in the rendered question and solution prompt. The adapter tries full step text and per-step character caps of 600, 400, 250 and 150 in order. If none fit 4,096 positions, it keeps the 150-character cap and drops trailing steps until the input fits or one step remains. The drop path is flagged as truncated and does not enforce a further cap on the last remaining step. The primary V4 score is the minimum positive-class softmax probability at the step markers. Mean and last are secondary. [V4 adapter](../src/tts/v4_prm.py#L53)

**Convention B.** Local selection requires a parsed answer and a present score from a successfully scored, untruncated input. Each parsed group takes the maximum usable member score. Equal group maxima favor the group containing the earliest original member, regardless of that member's score availability. The blind runner emits the earliest eligible member that achieves the winning maximum. With no usable local pick, the replay uses the BCAV vote. This is the operative interpretation of the short ORM argmax wording in the freeze. The preliminary candidate-level local tie-break gives different OlymMATH-Hard results for ORM 0.6B and appears only as a sensitivity diagnostic. [Group rule](../scripts/phase3_gate_tau.py#L78) · [Representative selection](../scripts/run_heldout_blind.py#L570)

**Prompted selection.** V1 selects the candidate with the highest usable outcome rating. V2 selects the highest usable minimum-step rating, excluding completeness from its primary score. Ties favor the earliest original candidate. Core V1/V2 use the core vote when eligible parsed candidates exist and none has a usable score. The BCAV replay uses its own vote for fallback. Missing scores do not act as zeros. [Prompted scoring](../src/tts/m3.py#L112) · [Process parser](../src/tts/m3_process.py#L80) · [Core selection](../src/tts/m3_evaluation.py#L26)

See [metric definitions](../results/README.md) for the distinction between measured full scorer time and gated replay. The accuracy and resource estimates use the saved inputs and frozen selection rule.
