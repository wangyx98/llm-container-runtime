Qwen2.5-7B-Instruct, C0 baseline, run2 (merged)

Base file: results/2026-12-29_02-09-34/results.csv (the raw run, 205 rows; it stays unchanged in the repo).
Samples: samples/generated/full/C0/qwen2.5-7b-instruct/run2.json (last changed in commit 0af34ac); the same sample code was executed in every source.

Positions 1-35 are the rows of the base file. Positions 36-205 (170 rows) are executions of the same
sample code on a clean host (the snapshot ready-8, restored before each batch):

| source | rows |
|---|---|
| results/2026-12-29_04-16-36 | 169 rows: positions 36-205 except 51 |
| results/2026-12-29_04-40-37 | 1 row: position 51 (q76980610) |

Reason. The sample at position 35 (q72518766) contains the line
"sudo dockerd --containerd=/run/containerd/containerd.sock &", identical to the command line of a dockerd
that was started at 2026-12-29 00:32:10, inside the execution of row 35, and was still running when the
base run ended; the docker.sock files it created stayed in place. Every row after position 35 of the base
run therefore ran on a host with a running dockerd on the system containerd, and position 136 (q75346313)
refused to run because of it (no verdict). Position 35 itself began on a clean host, so its row is kept.
The sample at position 51 (q76980610) also starts a dockerd in the background; it was executed in its own
batch as a precaution (no process was left behind in that batch).

Limitation. In the 169-row batch two helper processes were left running until the end of the batch: a faasd
provider under /var/lib/bench64540738 and a buildkitd under /var/lib/bench70704948 (see
logs/qwen2.5-7b-instruct_run2_rerun_36-205_excl51_leftover_origin.txt). The comparison of that batch with
the base run is in logs/qwen2.5-7b-instruct_run2_rerun_vs_original.txt.

Harness. All executions of this run used the harness with commit 99ef960 harness: decode subprocess output with errors=replace (non-UTF-8 output raised a driver exception and skipped the case cleanup)
(non-UTF-8 output of a solution is decoded with errors="replace" instead of raising).

Rows whose verdict differs from the base file (all other rows keep their verdict):
- position 136, q75346313: NOVERDICT -> FAIL

Rows that changed between PASS and FAIL: none.
Per-row provenance: logs/qwen2.5-7b-instruct_run2_merge_provenance.csv.
