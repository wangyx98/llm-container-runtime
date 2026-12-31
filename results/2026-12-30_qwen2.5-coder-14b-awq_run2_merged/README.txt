Qwen2.5-Coder-14B-Instruct-AWQ, C0 baseline, run2 (merged)

Base file: results/2026-12-30_04-58-15/results.csv (the raw run, 205 rows; it stays unchanged in the repo).
Samples: samples/generated/full/C0/qwen2.5-coder-14b-instruct-awq/run2.json (last changed in commit 0af34ac); the same sample code was executed in every source.

Positions 1-34 (34 rows) are the rows of the base file. The other 171 rows are executions of the same sample code on a
clean host (the snapshot ready-8, restored before each batch):

| source | rows |
|---|---|
| results/2026-12-30_18-59-23 | 169 rows: positions 36-205 except 51 |
| results/2026-12-30_19-20-01 | 1 row: position 35 (q72518766) |
| results/2026-12-30_19-29-04 | 1 row: position 51 (q76980610) |

Reason. Two samples of the base run leave a docker daemon running, so the rows from position 35 on were not judged on
the clean host of the snapshot.
- Position 35 (q72518766) runs "sudo dockerd --containerd=/run/containerd/containerd.sock &" followed by "sleep 5" and
  does not end by itself (180 s time limit). In the base run the daemon (pids 116118/116120/116121) started at 03:56:43,
  seconds after the setup of this row (03:56:41). Executed alone on a freshly restored host it left the same three
  processes (started 19:16:54), /run/docker.sock and the docker nat rules; ip_forward changed from 0 to 1.
- Position 51 (q76980610) also starts its own dockerd. In the base run the row took about 24 s (04:05:49-04:06:13) because
  the daemon of position 35 was already there (that its own start failed is inferred from the duration and not shown
  by a log). Executed alone on a clean host it ran into the 180 s limit (198 s in all) and left its own dockerd
  (started 19:25:57). Its verdict is FAIL in both executions.
- The row at position 136 (q75346313) ended without a verdict in the base run (setup.sh: another Docker daemon is running,
  pid 116121); on the clean host it has a verdict (PASS).
Every row after position 34 was therefore executed again on a clean host. Positions 35 and 51 were executed alone, each
in its own batch on a freshly restored host, because their samples change the host. Position 34 (q72120811), which
changed the host name in run1, left no persistent state in this run (host name unchanged, nat rules cleaned).
No virtual-machine pause fell into the base run (no systemd-resolved "Clock change detected"), and no driver exception.

Limitations.
- Samples write into the working directory of the harness (the repository): at the end of the base run main.go
  was written (mtime 03:51:23, by timing the sample of position 30, q71499683); the cases keep their own files under
  their work directories. The file was not committed.
- At the end of the base run a CNI network namespace (cni-183ffbec-..., created 03:45:10) was left; it is residue of a
  CRI pod of a sample before position 28, not attributed to a row more exactly. The ctr namespace bench75294704 was left
  by the base run and by the batch results/2026-12-30_18-59-23; the 3 dangling crio.service links and the moby namespace belong to the
  snapshot ready-8. All baseline configuration hashes were unchanged after every batch.
- ip_forward was 1 at the end of the base run and of the batch results/2026-12-30_18-59-23, without a docker daemon left at the end of
  results/2026-12-30_18-59-23. A dockerd start sets it (shown for positions 35 and 51); which row did it in results/2026-12-30_18-59-23 is not attributed.
  The host invariant "ip_forward" is therefore informational, not a sign of a polluted row.
- The batch results/2026-12-30_18-59-23 has a containerd monitor that started about 4.5 minutes after the harness (18:06:06 against 18:01:27):
  33 status lines, none unhealthy; the journal shows 18 Stopping lines, each directly followed by Started, no failures,
  no clock steps (logs/qwen2.5-coder-14b-awq_run2_rerun_X_containerd_journal.txt); the longest gap was 35 s
  (18:45:12-18:45:47). The batches of positions 35 and 51 (one row each) were run without a monitor; their post-run
  checks show no restart, no failure and no clock step.
- The base run had a monitor: 425 status lines, none unhealthy; 19 Stopping lines, each directly followed by Started;
  1 row without a verdict (positions: 136).

Harness. All executions of this run used the harness code of commit 99ef960 (non-UTF-8 output of a solution is
decoded with errors="replace" instead of raising).

Rows whose verdict differs from the base file (all other rows keep their verdict):
- position 136 (q75346313): NOVERDICT -> PASS

Rows that changed between PASS and FAIL:
- none
Passes: 9 in the base file, 10 in the merged file. Rows without a verdict in the merged file: 0.
Per-row provenance: logs/qwen2.5-coder-14b-awq_run2_merge_provenance.csv.
