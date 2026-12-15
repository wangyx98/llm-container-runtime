# C0 baseline, Claude Opus 5.5, full run 2: generation record

## Setup

- model: `claude-opus-5-5` (provider `anthropic`), condition `C0`, privilege note: True
- max_tokens 8192 on the first pass; no temperature sent (the model rejects the parameter; samples record temperature null)
- the API response may contain thinking blocks that are billed as output but are not stored; token usage was not recorded in the samples
- 205 cases, one sample per case; tags: `C0_full_run2` (first pass), `C0_full_run2_regen16k` (regeneration)

## First pass (max_tokens 8192)

- finish_reason: end_turn=199, length=4, refusal=2
- truncated (length): q56996594, q65981878, q73712931, q75697723
- refusal: q63752123, q79297389
- empty code: 6 (q56996594, q63752123, q65981878, q73712931, q75697723, q79297389)

## Regeneration policy and result

Truncated samples were regenerated ONCE with max_tokens 16384. Refusals were not regenerated and count as failures (reported separately). Whatever the second attempt returned is kept as the sample.

| case | first pass | after regeneration |
|---|---|---|
| q56996594 | length, max_tokens 8192, code 0 chars | length, max_tokens 16384, code 0 chars |
| q65981878 | length, max_tokens 8192, code 0 chars | length, max_tokens 16384, code 8376 chars |
| q73712931 | length, max_tokens 8192, code 0 chars | length, max_tokens 16384, code 0 chars |
| q75697723 | length, max_tokens 8192, code 0 chars | end_turn, max_tokens 16384, code 1285 chars |

## Final state of the sample file

- finish_reason: end_turn=200, length=3, refusal=2
- still truncated: q56996594, q65981878, q73712931
  - with partial text (truncated script is executed as is, expected to fail): q65981878
  - no visible text (reasoning used the whole limit; cause not recorded): q56996594, q73712931
- refusal: q63752123, q79297389
- empty code in total: 4

## Known limitation

When a response is truncated inside a code fence, the closing fence is missing and `extract_code` returns the whole response, including the opening fence line, as the code. Affected samples: q65981878. These scripts are cut off mid-block and fail either way, so the verdict does not depend on this. The extractor was deliberately not changed between runs, so that run 1 and run 2 are processed identically.

## Execution results

The VM was rebooted before the run and the pre-run state check was clean (no kubelet/k3s, no containers, no orphans, no bench leftovers).

- pass@1 (oracle passed): 165/205 = 80.5%
- samples without a verdict (setup or precondition failed): 0
- solutions that exited non-zero or timed out (not separated here): 30; of these 8 still passed the oracle (q70570825, q71572715, q73434226, q73941545, q74243015, q74317699, q76466526, q76666855)
- failures: 40; refusals q63752123, q79297389; truncated q65981878, q73712931, q56996594; the rest are not yet analysed

Comparison with run 1 (run 1 counted as 167/205 after re-executing the two environment failures, same code):

- pass in both: 154; fail in both: 27; pass in run 1 only: 13; pass in run 2 only: 11
- run 1 only: q59763024, q59811664, q65981878, q69088569, q70089899, q71218538, q72120811, q72990088, q73029815, q74677606, q76435593, q77179505, q78400979
- run 2 only: q49877639, q58642878, q59393496, q62874903, q64540738, q67607380, q70231694, q72298729, q75052934, q76379942, q78814823
- identical generated code in both runs: 4/205 cases

After the run, two model-made leftovers were found and removed by hand: a directory named `''` in the repository root (three registry host directories created by a model solution) and `/var/lib/bench59763024-fix` (q59763024). Both are products of model solutions, no case script was changed. They are not expected to have affected other cases; this was not verified.
