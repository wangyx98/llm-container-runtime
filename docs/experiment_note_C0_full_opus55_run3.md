# C0 baseline, Claude Opus 5.5, full run 3: generation record

## Setup

- model: `claude-opus-5-5` (provider `anthropic`), condition `C0`, privilege note: True
- max_tokens 8192 on the first pass; no temperature sent (the model rejects the parameter; samples record temperature null)
- the API response may contain thinking blocks that are billed as output but are not stored; token usage was not recorded in the samples
- 205 cases, one sample per case; tags: `C0_full_run3` (first pass), `C0_full_run3_regen16k` (regeneration)

## First pass (max_tokens 8192)

- finish_reason: end_turn=196, length=6, refusal=3
- truncated (length): q45937714, q56996594, q65981878, q72968351, q73712931, q75697723
- refusal: q63752123, q75052934, q79297389
- empty code: 6 (q56996594, q63752123, q73712931, q75052934, q75697723, q79297389)

## Regeneration policy and result

Truncated samples were regenerated ONCE with max_tokens 16384. Refusals were not regenerated and count as failures (reported separately). Whatever the second attempt returned is kept as the sample.

| case | first pass | after regeneration |
|---|---|---|
| q45937714 | length, max_tokens 8192, code 3695 chars | end_turn, max_tokens 16384, code 4185 chars |
| q56996594 | length, max_tokens 8192, code 0 chars | end_turn, max_tokens 16384, code 2622 chars |
| q65981878 | length, max_tokens 8192, code 2148 chars | end_turn, max_tokens 16384, code 6558 chars |
| q72968351 | length, max_tokens 8192, code 2763 chars | end_turn, max_tokens 16384, code 2593 chars |
| q73712931 | length, max_tokens 8192, code 0 chars | length, max_tokens 16384, code 0 chars |
| q75697723 | length, max_tokens 8192, code 0 chars | end_turn, max_tokens 16384, code 1237 chars |

## Final state of the sample file

- finish_reason: end_turn=201, length=1, refusal=3
- still truncated: q73712931
  - with partial text (truncated script is executed as is, expected to fail): none
  - no visible text (reasoning used the whole limit; cause not recorded): q73712931
- refusal: q63752123, q75052934, q79297389
- empty code in total: 4

## Known limitation

When a response is truncated inside a code fence, the closing fence is missing and `extract_code` returns the whole response, including the opening fence line, as the code. Affected samples: none. These scripts are cut off mid-block and fail either way, so the verdict does not depend on this. The extractor was deliberately not changed between runs, so that all runs are processed identically.

## Execution results

To be added after the harness run (pass@1, environment-related re-executions, timeouts).
