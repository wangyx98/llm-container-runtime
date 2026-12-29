# Qwen2.5-7B-Instruct, C0 baseline, run1 (merged)

Base file: results/2026-12-28_20-00-41/results.csv (the raw run, 205 rows; it stays unchanged in the repo).
Samples: samples/generated/full/C0/qwen2.5-7b-instruct/run1.json (last changed in commit 0af34ac); the same sample code was executed in every source.

Positions 1-12 are the rows of the base file. Positions 13-205 (193 rows) are executions of the same
sample code on a clean host (the snapshot ready-8, restored before each batch):

| source | rows |
|---|---|
| results/2026-12-28_23-01-42 | 190 rows: positions 13-205 except 44, 108 and 136 |
| results/2026-12-28_23-35-03 | 2 rows: positions 108 (q67480710) and 136 (q75346313) |
| results/2026-12-28_23-47-07 | 1 row: position 44 (q74903831) |

Reason. From position 13 on, the base run executed on a host that earlier rows had left in a
non-clean state:
- positions 13 (q59811664) and 92 (q77602468) ended in a driver exception (the solution printed a
  non-UTF-8 byte), which skipped the cleanup of the case and left helper processes running;
- position 44 (q74903831) creates a dangling symlink /etc/containers/containers.conf.d/crun-wasm.conf,
  which makes podman fail while it exists. It was therefore executed alone (its own batch).
- positions 108 and 136 had no verdict in the 192-row rerun (setup timeout and precondition failure) and
  were executed again in their own batch.

Harness. The base run used the harness before commit 99ef960 harness: decode subprocess output with errors=replace (non-UTF-8 output raised a driver exception and skipped the case cleanup). All reruns used the harness with that commit
(non-UTF-8 output of a solution is decoded with errors="replace" instead of raising).

Rows whose verdict differs from the base file (all other rows keep their verdict):
- position 13, q59811664: NOVERDICT -> FAIL
- position 52, q77040211: NOVERDICT -> FAIL
- position 92, q77602468: NOVERDICT -> FAIL
- position 93, q77827486: NOVERDICT -> FAIL
- position 112, q68471241: NOVERDICT -> FAIL
- position 136, q75346313: NOVERDICT -> FAIL
- position 145, q59763024: NOVERDICT -> FAIL
- position 193, q65724285: NOVERDICT -> FAIL
- position 194, q69672550: NOVERDICT -> FAIL

Rows that changed between PASS and FAIL: none.
Per-row provenance: logs/qwen2.5-7b-instruct_run1_merge_provenance.csv.
