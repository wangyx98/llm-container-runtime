# Experiment note: C0 full run, Claude Opus 5.5, pass@1, run 1

Written 2026-12-14. Generated from the sample files, not typed by hand.

## What was generated

- Samples file: `samples/generated/full/C0/claude-opus-5.5/run1.json` (205 samples, one per case, all categories of `cases/`).
- Backup of the first pass before regeneration: `samples/generated/full/C0/claude-opus-5.5/run1.before_regen.json`.
- Provider and model: `anthropic`, `claude-opus-5-5`. One generation per case (pass@1).
- Prompt: each case's `task.txt` plus the fixed privilege sentence (`--privilege-note`, passwordless sudo). No environment snapshot (condition C0).
- Temperature: not sent. The model rejected `temperature=0.7` in the pilot, so the provider default applies and the samples record `temperature: null`.
- `max_tokens`: 8192 for the first pass.
- The API key was typed into the shell with `read -rs` and was never written to a file or to the logs.

## Truncated, refused and empty samples

First pass at 8192 tokens: 6 samples were cut off at the limit (`finish_reason` = `length`), 2 were refusals (`finish_reason` = `refusal`), and 7 had no extracted code in total.
Of the 6 truncated samples, 5 had an EMPTY response text: the token limit was reached before the model wrote any visible text. The harness keeps only text blocks of the response and does not record token usage or block types, so what used up the tokens (for example reasoning that is not returned as text) was not recorded and is not known.

Policy applied:

1. **Truncated samples were regenerated once** with `max_tokens` 16384 (tag `C0_full_run1_regen16k`). A response with no visible answer because of a token budget is treated as a measurement artefact, not as the model's answer. Each case was regenerated at most once; a second truncation is kept as is.
2. **Refusals were not regenerated.** A refusal is the model's own output and counts as a failed case. Report these cases separately from wrong answers.
3. Because of 1, these cases used a different `max_tokens` (16384) from the other cases (8192). The tag in the sample identifies them.

### Regenerated cases

| case | category | first pass | after | text chars before | text chars after |
|---|---|---|---|---|---|
| q45937714 | configuration | length | end_turn | 995 | 9000 |
| q65981878 | diagnostics | length | end_turn | 0 | 7500 |
| q78687277 | diagnostics | length | end_turn | 0 | 6102 |
| q73712931 | filesystem | length | length | 0 | 0 |
| q75697723 | filesystem | length | end_turn | 0 | 1709 |
| q56996594 | isolation | length | end_turn | 0 | 2523 |

### Final state of the samples file

- Samples: 205; still truncated: 1; no code at all: 3.
- Still truncated after regeneration (kept as failures, not regenerated again): q73712931 (response text 0 chars at 16384 tokens).
- Refusals (kept as failures): q63752123, q79297389.
- Empty for another reason: none.

## How to read the results

- A sample with no code fails the oracle by construction. In the write-up, separate three failure kinds: wrong answer, refusal, and no answer within the token limit.
- The 16384-token cases are a documented exception to the single `max_tokens` setting.
- Not recorded by this run: token usage and the type of each response block. Recording them would have shown why some responses ended with no text.
- The harness environment was validated before this run: all 482 `reference_solution` and `alt_valid_*` fixture samples passed in full order (results of 2026-12-13_02-23-55).
