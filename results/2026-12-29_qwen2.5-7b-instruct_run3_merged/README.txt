Qwen2.5-7B-Instruct, C0 baseline, run3 (merged)

Base file: results/2026-12-29_07-28-05/results.csv (the raw run, 205 rows; it stays unchanged in the repo).
Samples: samples/generated/full/C0/qwen2.5-7b-instruct/run3.json (last changed in commit 0af34ac); the same sample code was executed in every source.

Positions 1-31, 33-130 and 132-137 (135 rows) are the rows of the base file. The other 70 rows are executions of
the same sample code on a clean host (the snapshot ready-8, restored before each batch):

| source | rows |
|---|---|
| results/2026-12-29_19-43-47 | 69 rows: positions 32, 131 and 139-205 |
| results/2026-12-29_20-07-13 | 1 row: position 138 (q75622952) |

Reason. The sample at position 138 (q75622952) runs "sudo systemctl restart containerd" and then
"sudo systemctl stop containerd" (sudo log at 2026-12-29 06:46:04, the same second as the two Stopping lines of the
containerd unit) and does not start the service again. The system containerd stayed stopped from 06:46:04 to
06:54:28 (journal: no Starting line in between; the monitor shows "inactive" at 06:46:44, 06:48:44, 06:50:44 and
06:52:44 and "active" at 06:54:44). The rows executed in that interval (about positions 138-160 by the done counter
of the monitor) ran without the system containerd; positions 140, 150 and 153 show errors about
/run/containerd/containerd.sock in the base run and none in the clean-host batch. Evidence:
logs/qwen2.5-7b-instruct_run3_diagnosis2.txt, logs/qwen2.5-7b-instruct_run3_diagnosis3.txt and
logs/qwen2.5-7b-instruct_run3_diagnosis5.txt (the sudo commands of the second in which the service was started again).
Every row after position 138 was therefore executed again on a clean host. Position 138 was executed alone in its own
batch because its sample stops the service; the post-run check of that batch reports no main pid for the system
containerd (logs/qwen2.5-7b-instruct_run3_rerun_Y_post_run_checks.txt,
logs/qwen2.5-7b-instruct_run3_rerun_Y_containerd_state.txt).

Two virtual-machine pauses fell into the base run (the realtime clock ran ahead of the monotonic clock by 3003 s
between 05:07:42 and 05:57:46 and by 489 s between 07:05:26 and 07:13:41; logs/qwen2.5-7b-instruct_run3_diagnosis.txt).
By the time of the first sudo line of each row they fell into position 32 and position 190 (approximate attribution);
both positions were executed again. Position 131 (q73550556) ended in the base run with "containerd did not answer
... within 30 s" for the lab's own containerd; it was executed again to see whether the process left by position 87
(see Limitations) had an influence. The same error occurred again on the clean host. Positions 88-137 are kept from
the base run.

Limitations.
- The sample at position 87 (q76379942, attributed by path and pid order) ran "sudo .../bin/containerd restart" and
  left a sleeping sudo process without children at the end of the base run. It held no socket, the configuration
  hashes were unchanged, and no effect on the following rows was found
  (logs/qwen2.5-7b-instruct_run3_diagnosis3.txt, logs/qwen2.5-7b-instruct_run3_diagnosis4.txt).
- At the end of the base run two helper processes were left running: a faasd provider under /var/lib/bench64540738
  (position 68) and a buildkitd under /var/lib/bench70704948 (position 195); the buildkitd was left again at the end
  of the batch results/2026-12-29_19-43-47. The ctr namespace bench75294704 and the DNS line of /etc/systemd/resolved.conf are left by cases;
  they are recorded and not treated as contamination.
- The batch results/2026-12-29_19-43-47 has no containerd monitor (the monitor session did not exist when checked). The service is documented
  by the journal only: 6 restarts, each directly followed by Started, no failures
  (logs/qwen2.5-7b-instruct_run3_rerun_X_checks.txt).
- In the batch results/2026-12-29_19-43-47 the sample at position 182 (q70714501) runs "containerd restart" (sudo log at 19:26:02); no extra
  containerd daemon was left (logs/qwen2.5-7b-instruct_run3_rerun_X_diagnosis.txt,
  logs/qwen2.5-7b-instruct_run3_rerun_X_attribution.txt).
- The journal of the host lost messages of session-3.scope around 05:58 and 06:30 (journald rate limit, 3569
  messages), so the sudo log is incomplete there (logs/qwen2.5-7b-instruct_run3_diagnosis4.txt).

Harness. All executions of this run used the harness with commit 99ef960
(non-UTF-8 output of a solution is decoded with errors="replace" instead of raising).

Rows whose verdict differs from the base file (all other rows keep their verdict):
- none

Rows that changed between PASS and FAIL: none
Per-row provenance: logs/qwen2.5-7b-instruct_run3_merge_provenance.csv.
