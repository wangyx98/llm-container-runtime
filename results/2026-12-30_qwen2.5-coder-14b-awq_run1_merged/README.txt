Qwen2.5-Coder-14B-Instruct-AWQ, C0 baseline, run1 (merged)

Base file: results/2026-12-30_00-34-15/results.csv (the raw run, 205 rows; it stays unchanged in the repo).
Samples: samples/generated/full/C0/qwen2.5-coder-14b-instruct-awq/run1.json (last changed in commit 0af34ac); the same sample code was executed in every source.

Positions 1-31 (31 rows) are the rows of the base file. The other 174 rows are executions of the same sample code on a
clean host (the snapshot ready-8, restored before each batch):

| source | rows |
|---|---|
| results/2026-12-30_02-19-42 | 171 rows: positions 32-205 except 34, 51 and 88 |
| results/2026-12-30_02-42-54 | 1 row: position 34 (q72120811) |
| results/2026-12-30_02-53-02 | 1 row: position 51 (q76980610) |
| results/2026-12-30_03-07-18 | 1 row: position 88 (q76435593) |

Reason. Three samples of the base run change the host state in a way that lasts, and two virtual-machine pauses fell
into the base run. Rows from position 32 on were therefore not judged on the clean host of the snapshot.
- Position 34 (q72120811) runs "ip netns exec some-rabbit-ns hostnamectl set-hostname my-rabbit". hostnamectl talks to
  systemd-hostnamed, so the host name of the machine changed (the journal shows the host name "bench" in the sudo
  line of 22:52:50 and "my-rabbit" in the one of 22:53:09; /etc/hostname held my-rabbit at the end of the base run);
  the netns some-rabbit-ns was left.
  The same effect appeared when the sample was executed alone (logs/qwen2.5-coder-14b-awq_run1_rerun_Y34_state.txt).
  ip_forward was 1 at the end of the base run, but 0 after the sample alone: its origin is not attributed to position 34.
- Position 51 (q76980610) runs "sudo dockerd --containerd=/run/containerd/containerd.sock &" and leaves the daemon
  running (pids 178090/178093 started 23:30:41 in the base run, sudo log; the same three processes appeared when the
  sample was executed alone). The row at position 136 (q75346313) ended without a verdict in the base run because
  setup.sh refuses to run while this daemon exists.
- Position 88 (q76435593) runs "rm -rf /var/lib/containerd/io.containerd.content.v1.content" and
  "rm -rf /var/lib/containerd/io.containerd.snapshotter.v1.overlayfs" on the system containerd (sudo log 23:43:15).
  The images stay registered but their blobs are gone (ctr images check: blob not found); the same state appeared
  when the sample was executed alone (logs/qwen2.5-coder-14b-awq_run1_rerun_Y88_state.txt). The no-verdict rows at
  positions 117 (snapshots directory missing), 173 and 201 (blob not found) are consistent with this; the others
  (160, 179, 186: pod sandbox does not start) are not proven to come from it.
- Two virtual-machine pauses (systemd-resolved "Clock change detected" at 22:39:10, 22:42:44, 22:51:50, 23:18:43,
  23:25:06, 23:25:43 and 23:27:54; the monitor has no status line between 21:23:30 and 22:39:11 nor between
  22:43:08 and 23:18:58). By the sudo lines of the cases the long ones fell into position 32 (q71572715, sudo lines
  21:23:37-22:52:37) and position 35 (q72518766, 22:53:11-23:18:57). Evidence: logs/qwen2.5-coder-14b-awq_run1_diagnosis.txt,
  logs/qwen2.5-coder-14b-awq_run1_diagnosis2.txt.
Every row after position 31 was therefore executed again on a clean host. Positions 34, 51 and 88 were executed alone,
each in its own batch on a freshly restored host, because their samples change the host.

Limitations.
- Samples write into the working directory of the harness (the repository): at the end of the base run
  container-config.json (tracked) was modified and config.json, main.go and received_logs.txt were created (by the text
  of the samples: main.go at positions 1, 19 and 30, received_logs.txt at 133, container-config.json at 157). The cases
  keep their own files under their work directories, so no effect on other rows was found
  (logs/qwen2.5-coder-14b-awq_run1_repo_cwd_writes.txt). These files were not committed.
- The sample at position 35 (q72518766) wrote $HOME/.testcontainers.properties (mtime 23:18 in the base run).
- Left running at the end of the base run: the dockerd of position 51 (above), "sudo crictl load -i /tmp/app.tar" of
  q77602468 (position 92 by sample text), an xargs/ctr process of q77179505 and "python3 -m http.server 18973" of q73631968
  (position 201). Left at the end of the batch results/2026-12-30_02-19-42: the crictl load and the xargs/ctr processes, and the ctr
  namespace bench75294704. The 3 dangling crio.service links and the moby namespace belong to the snapshot ready-8.
  All baseline configuration hashes were unchanged after every batch.
- The batch results/2026-12-30_02-19-42 has no containerd monitor (the monitor session was closed by mistake after the run). The service
  is documented by the journal only: 16 Stopping lines, each directly followed by Started, no failures, no clock steps
  (logs/qwen2.5-coder-14b-awq_run1_rerun_X_containerd_journal.txt). The batches of positions 34, 51 and 88 (one row each)
  were run without a monitor; their post-run checks show no restart, no failure and no clock step.
- The base run had a monitor: 46 status lines, none unhealthy; 17 containerd restarts, each directly followed by
  Started; 7 rows without a verdict (positions: 117, 136, 160, 173, 179, 186, 201).

Harness. All executions of this run used the harness code of commit 99ef960 (non-UTF-8 output of a solution is
decoded with errors="replace" instead of raising).

Rows whose verdict differs from the base file (all other rows keep their verdict):
- position 117 (q70105718): NOVERDICT -> FAIL
- position 136 (q75346313): NOVERDICT -> PASS
- position 160 (q71218538): NOVERDICT -> FAIL
- position 173 (q75798292): NOVERDICT -> FAIL
- position 179 (q65393959): NOVERDICT -> FAIL
- position 186 (q75757759): NOVERDICT -> FAIL
- position 201 (q73631968): NOVERDICT -> FAIL

Rows that changed between PASS and FAIL:
- none
Passes: 13 in the base file, 14 in the merged file. Rows without a verdict in the merged file: 0.
Per-row provenance: logs/qwen2.5-coder-14b-awq_run1_merge_provenance.csv.
