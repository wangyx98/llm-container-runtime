# Pass@3 analysis: Qwen2.5-Coder-14B-Instruct-AWQ, C0 baseline

Written by scripts/analyze_qwen2.5-coder-14b-awq_pass_at_3.py from the three official merged results files (run1, run2, run3; the rows of runs 1 and 2 after the first host-changing sample were executed again on a clean host, run3 ran in protocol-B batches, see the README.txt of each merged folder). Every number below is computed from those files.

Files: run1: `results/2026-12-30_qwen2.5-coder-14b-awq_run1_merged/results.csv`; run2: `results/2026-12-30_qwen2.5-coder-14b-awq_run2_merged/results.csv`; run3: `results/2026-12-30_qwen2.5-coder-14b-awq_run3_merged/results.csv`.
Sampling (read from the sample files): temperature 0.7, top_p 0.8, config B, max_tokens 8192, one sample per case and run, 205 cases; samples cut at the token limit: run1 1, run2 0, run3 0. The three runs are independent attempts of the same model.

## Headline

| | run1 | run2 | run3 | mean of 3 runs | pass@3 (at least one run) |
|---|---|---|---|---|---|
| oracle passed (plain pass@1) | 14/205 = 6.8% | 10/205 = 4.9% | 15/205 = 7.3% | 13.0/205 = 6.3% | 18/205 = 8.8% |
| oracle passed and the script ended normally (finish-normally) | 12/205 = 5.9% | 6/205 = 2.9% | 12/205 = 5.9% | 10.0/205 = 4.9% | 15/205 = 7.3% |

- With exactly three runs, pass@3 is the share of cases solved by at least one run, which equals the estimator of `compute_pass_at_3.py` (output kept in `logs/full_qwen2.5-coder-14b-awq_pass_at_3.txt`, by category in `logs/full_qwen2.5-coder-14b-awq_pass_at_3_by_category.txt`).
- The `--strict` count (setup and precondition ok) equals the plain count in every run: no row of the merged files is without a verdict.
- pass@3 is oracle-selected coverage: the oracle picks the winning run, so it is an upper bound of what a system without an oracle could reach; pass@1 is the single-answer figure.
- 'finish-normally' is not the `--strict` flag: it also requires `solution_executed` (the script returned with exit status 0 before the 180 s timeout). The audits (docs/audit_C0_qwen2.5-coder-14b-awq_run{1,2,3}.md) found no false positive among the 39 passing rows; the rows that do not finish normally have the right end state.

## How often a case is solved

| runs that solved the case | cases | share of 205 |
|---|---|---|
| 3 of 3 | 10 | 4.9% |
| 2 of 3 | 1 | 0.5% |
| 1 of 3 | 7 | 3.4% |
| 0 of 3 | 187 | 91.2% |

- Solved in every run: 10 cases. Solved in one or two runs only: 8 cases (sampling variance: a different sample of the same model solves them or not). Never solved: 187 cases.
- pass@3 (8.8%) is higher than the mean pass@1 (6.3%) by 2.4 percentage points, and all of the gain comes from the 8 cases that were solved in one or two runs.

## The 18 cases that were solved at least once

P = oracle passed and the script ended normally; Px = oracle passed, but the script did not end normally (timeout or non-zero exit); - = failed.

| case | category | run1 | run2 | run3 | runs solved |
|---|---|---|---|---|---|
| q40403025 | compatibility | P | P | P | 3 |
| q58370120 | compatibility | P | P | P | 3 |
| q68630961 | compatibility | P | P | P | 3 |
| q71419398 | compatibility | P | P | P | 3 |
| q74317699 | compatibility | Px | Px | Px | 3 |
| q58429514 | configuration | P | Px | P | 3 |
| q78018481 | configuration | P | Px | P | 3 |
| q75346313 | diagnostics | P | P | P | 3 |
| q70936917 | filesystem | P | P | P | 3 |
| q71671179 | networking | Px | Px | Px | 3 |
| q64513122 | compatibility | P | - | P | 2 |
| q76466526 | compatibility | P | - | - | 1 |
| q77221042 | compatibility | - | - | Px | 1 |
| q74595501 | filesystem | - | - | P | 1 |
| q61994952 | isolation | P | - | - | 1 |
| q79297389 | isolation | - | - | P | 1 |
| q60208766 | networking | P | - | - | 1 |
| q62408028 | networking | - | - | P | 1 |

## By category

| category | cases | run1 | run2 | run3 | mean pass@1 | solved at least once | pass@3 |
|---|---|---|---|---|---|---|---|
| compatibility | 58 | 7 | 5 | 7 | 10.9% | 8 | 13.8% |
| configuration | 38 | 2 | 2 | 2 | 5.3% | 2 | 5.3% |
| diagnostics | 46 | 1 | 1 | 1 | 2.2% | 1 | 2.2% |
| filesystem | 34 | 1 | 1 | 2 | 3.9% | 2 | 5.9% |
| isolation | 12 | 1 | 0 | 1 | 5.6% | 2 | 16.7% |
| networking | 17 | 2 | 1 | 2 | 9.8% | 3 | 17.6% |

pass@1 columns are counts of passed cases; the mean pass@1 and pass@3 are shares of the cases of the category.

## Cases that only one run solved

| run | cases solved by this run only |
|---|---|
| run1 | q76466526 (P), q61994952 (P), q60208766 (P) |
| run2 | none |
| run3 | q77221042 (Px), q74595501 (P), q79297389 (P), q62408028 (P) |

## Reading notes

- 10 cases are solved in every run (6 of them with a normal exit in every run); 8 cases are solved in one or two runs only; 187 cases are not solved in any of the three runs.
- The union of the three runs has 3 cases more than the best single run (15): the runs differ in a few cases only.
- No row of the three merged files is without a verdict. Host problems found during the runs (samples that changed the host, virtual-machine pauses) were attributed and the rows that could have been affected were run again on a clean host; the README.txt of each merged folder lists them. This does not prove that no failure was influenced by the host.
- The failure kinds of every run (script did not exit normally versus oracle failed) are in docs/results_C0_qwen2.5-coder-14b-awq.md; why the solutions fail has not been analysed in this document.
