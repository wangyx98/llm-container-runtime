# Pass@3 analysis: Qwen2.5-Coder-32B-Instruct-AWQ, C0 baseline

Written by scripts/analyze_qwen2.5-coder-32b-awq_pass_at_3.py from the three official merged results files (run1, run2, run3; protocol B, clean-host batches, see the README.txt of each merged folder). Every number below is computed from those files.

Files: run1: `results/2026-12-31_qwen2.5-coder-32b-awq_run1_merged/results.csv`; run2: `results/2026-12-31_qwen2.5-coder-32b-awq_run2_merged/results.csv`; run3: `results/2027-01-01_qwen2.5-coder-32b-awq_run3_merged/results.csv`.
Sampling (read from the sample files): temperature 0.7, top_p 0.8, config B, max_tokens 8192, one sample per case and run, 205 cases; samples cut at the token limit: run1 1, run2 0, run3 0. The three runs are independent attempts of the same model.

## Headline

| | run1 | run2 | run3 | mean of 3 runs | pass@3 (at least one run) |
|---|---|---|---|---|---|
| oracle passed (plain pass@1) | 18/205 = 8.8% | 18/205 = 8.8% | 17/205 = 8.3% | 17.7/205 = 8.6% | 23/205 = 11.2% |
| oracle passed and the script ended normally (finish-normally) | 15/205 = 7.3% | 16/205 = 7.8% | 15/205 = 7.3% | 15.3/205 = 7.5% | 21/205 = 10.2% |

- With exactly three runs, pass@3 is the share of cases solved by at least one run, which equals the estimator of `compute_pass_at_3.py` (output kept in `logs/full_qwen2.5-coder-32b-awq_pass_at_3.txt`, by category in `logs/full_qwen2.5-coder-32b-awq_pass_at_3_by_category.txt`).
- The `--strict` count (setup and precondition ok) equals the plain count in every run: no row of the merged files is without a verdict.
- pass@3 is oracle-selected coverage: the oracle picks the winning run, so it is an upper bound of what a system without an oracle could reach; pass@1 is the single-answer figure.
- 'finish-normally' is not the `--strict` flag: it also requires `solution_executed` (the script returned with exit status 0 before the 180 s timeout). The audits (docs/audit_C0_qwen2.5-coder-32b-awq_run{1,2,3}.md) found no false positive among the 53 passing rows; the rows that do not finish normally have the right end state.

## How often a case is solved

| runs that solved the case | cases | share of 205 |
|---|---|---|
| 3 of 3 | 14 | 6.8% |
| 2 of 3 | 2 | 1.0% |
| 1 of 3 | 7 | 3.4% |
| 0 of 3 | 182 | 88.8% |

- Solved in every run: 14 cases. Solved in one or two runs only: 9 cases (sampling variance: a different sample of the same model solves them or not). Never solved: 182 cases.
- pass@3 (11.2%) is higher than the mean pass@1 (8.6%) by 2.6 percentage points, and all of the gain comes from the 9 cases that were solved in one or two runs.

## The 23 cases that were solved at least once

P = oracle passed and the script ended normally; Px = oracle passed, but the script did not end normally (timeout or non-zero exit); - = failed.

| case | category | run1 | run2 | run3 | runs solved |
|---|---|---|---|---|---|
| q40403025 | compatibility | P | P | P | 3 |
| q58370120 | compatibility | P | P | P | 3 |
| q63478550 | compatibility | P | P | P | 3 |
| q64513122 | compatibility | P | P | P | 3 |
| q68630961 | compatibility | P | P | P | 3 |
| q74317699 | compatibility | Px | Px | Px | 3 |
| q76466526 | compatibility | P | P | P | 3 |
| q58429514 | configuration | Px | P | Px | 3 |
| q62675268 | configuration | P | P | P | 3 |
| q75817724 | configuration | P | P | P | 3 |
| q74804543 | diagnostics | P | P | P | 3 |
| q75346313 | diagnostics | P | P | P | 3 |
| q70936917 | filesystem | P | P | P | 3 |
| q69672550 | networking | P | P | P | 3 |
| q69103103 | configuration | Px | Px | - | 2 |
| q60208766 | networking | P | P | - | 2 |
| q65650082 | compatibility | - | P | - | 1 |
| q71419398 | compatibility | - | - | P | 1 |
| q77663923 | compatibility | - | P | - | 1 |
| q74595501 | filesystem | P | - | - | 1 |
| q70714501 | isolation | P | - | - | 1 |
| q70710123 | networking | - | - | P | 1 |
| q71671179 | networking | - | - | P | 1 |

## By category

| category | cases | run1 | run2 | run3 | mean pass@1 | solved at least once | pass@3 |
|---|---|---|---|---|---|---|---|
| compatibility | 58 | 7 | 9 | 8 | 13.8% | 10 | 17.2% |
| configuration | 38 | 4 | 4 | 3 | 9.6% | 4 | 10.5% |
| diagnostics | 46 | 2 | 2 | 2 | 4.3% | 2 | 4.3% |
| filesystem | 34 | 2 | 1 | 1 | 3.9% | 2 | 5.9% |
| isolation | 12 | 1 | 0 | 0 | 2.8% | 1 | 8.3% |
| networking | 17 | 2 | 2 | 3 | 13.7% | 4 | 23.5% |

pass@1 columns are counts of passed cases; the mean pass@1 and pass@3 are shares of the cases of the category.

## Cases that only one run solved

| run | cases solved by this run only |
|---|---|
| run1 | q74595501 (P), q70714501 (P) |
| run2 | q65650082 (P), q77663923 (P) |
| run3 | q71419398 (P), q70710123 (P), q71671179 (P) |

## Reading notes

- 14 cases are solved in every run (12 of them with a normal exit in every run); 9 cases are solved in one or two runs only; 182 cases are not solved in any of the three runs.
- The union of the three runs has 5 cases more than the best single run (18): the runs differ in a few cases only.
- No row of the three merged files is without a verdict. Host problems found during the runs (containerd outages, leftovers of samples) were attributed and the rows that could have been affected were run again on a clean host; the README.txt of each merged folder lists them. This does not prove that no failure was influenced by the host.
- The failure kinds of every run (script did not exit normally versus oracle failed) are in docs/results_C0_qwen2.5-coder-32b-awq.md; why the solutions fail has not been analysed in this document.
