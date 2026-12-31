Qwen2.5-Coder-32B-Instruct-AWQ, C0 baseline, run1 (merged, protocol B with clean-host reruns)

Samples: samples/generated/full/C0/qwen2.5-coder-32b-instruct-awq/run1.json (last changed in commit 0af34ac); the same sample code was executed in every batch.
There is no raw run for this file. Before the run, scripts/prescan_samples.py read the text of the 205 samples and sorted
them into batches (plan: logs/qwen2.5-coder-32b-awq_run1_plan.txt, id lists logs/qwen2.5-coder-32b-awq_run1_plan_*.txt). Every batch ran on a freshly restored host
(the snapshot ready-8) and was followed by the post-run checks and a push of its evidence. Inside a batch the samples run in the order of the
samples file; the batches ran in the order below, so the order across batches differs from the other runs (on a clean host the rows are
independent of each other).

Planned batches (rows as planned; the last column counts the rows that are in this file from the batch):
| batch | planned | in this file | source | what it holds |
|---|---|---|---|---|
| T0 | 167 | 166 | results/2026-12-30_23-28-29 | samples without any sign of a lasting host change |
| T2 | 34 | 26 | results/2026-12-31_00-18-36 | samples that touch shared host state (a second containerd, writes under /etc, listeners, installs, iptables/netns, restarts of the system containerd) |
| T1 position 35 | 1 | 1 | results/2026-12-31_00-41-23 | q72518766 alone: starts a dockerd of its own |
| T1 position 51 | 1 | 1 | results/2026-12-31_00-50-41 | q76980610 alone: starts a dockerd on /run/docker.sock |
| T1 position 94 | 1 | 1 | results/2026-12-31_00-54-27 | q78018481 alone: rm -rf /var/lib/containerd/shim/* (the directory does not exist on the host, so nothing was deleted: a false alarm of the pre-scan) |
| T1 position 101 | 1 | 1 | results/2026-12-31_00-57-31 | q61738905 alone: pre-scan false alarm (dockerd and rm only appear inside echo text) |
Clean-host reruns (a fresh restore, own batch, replace the row of the same case):
| rerun | rows | source | replaces rows of | why |
|---|---|---|---|---|
| R121 | 1 | results/2026-12-30_23-59-29 | T0 | position 121 q71482106 had no verdict in T0 |
| R28 | 8 | results/2026-12-31_00-34-20 | T2 | containerd could not start from 00:14:10 on during T2 (see below) |

What happened in the batches (details in logs/qwen2.5-coder-32b-awq_run1_<batch>_*):
- T0: all 167 rows, containerd was never restarted, no driver exception. One row had no verdict: position 121 q71482106, whose precondition
  needs exactly 3 processes named pause on the whole host. At the end of T0 one pause process (pid 58649, started 22:41:37, cgroup /k8s.io/...)
  was still running; it was left before position 121 ran. The sample that left it is probably position 26 q69088569 (its sudo window 22:41:09-22:41:43
  covers 22:41:37), which is inferred from the times, not proven. The precondition output is not stored in the result row, so that the extra process caused the failure
  is the best explanation, not a read message. Rerun R121 on a clean host: the precondition passed, the oracle failed (the script of the sample has a shell syntax error).
- T2: rows up to batch row 27 ran with a working containerd. Containerd had a TOML error between 00:11:39 and 00:11:55 (inside the window of q74562978,
  position 82) and recovered by itself at 00:11:57. The sample of q70714501 (position 182) wrote /etc/systemd/system/containerd.service.d/override.conf with ExecStartPost=/bin/chown root:testuser ...;
  the cleanup of that case deletes the user testuser but removes only a drop-in that contains --cri-socket. From 00:14:10 every start of containerd failed with
  "chown: invalid group: root:testuser" (journal evidence in logs/qwen2.5-coder-32b-awq_run1_T2_dropin_evidence.txt). The oracle of q70714501 itself had passed before that. The seven rows after it
  (T2 batch rows 28-34) and, as a precaution, q62675268 (its setup uses podman, and /etc/containers/containers.conf.d/wasm.conf, left at 00:09:39 inside the window of q74903831 (position 44; the sample of that case writes a containers.conf, the attribution is from the time), was still there)
  were run again as R28 on a clean host. R28 had no restart or failure of containerd, no leftover, and an empty containers.conf.d.
  Verdicts of the T2 rows that changed in R28: 184 q74592511 NOVERDICT -> FAIL, 201 q73631968 NOVERDICT -> FAIL.
- T1 batches: one row each. T1_35 left no dockerd process but a docker0 bridge, the docker nat rules, /var/lib/docker and ip_forward=1; T1_51 left its dockerd running (pid 6584, /run/docker.sock);
  T1_94 and T1_101 left nothing. In T1_35 the file /tmp/run_start.txt was overwritten after the run, so the time-window checks of the standard script
  looked at the wrong period; they were redone with the true window (logs/qwen2.5-coder-32b-awq_run1_T1_35_window_check.txt).
- The standard post-run script of T2 got the run session instead of the monitor session, so its monitor line count was 0; the monitor output was taken from the tmux
  pane afterwards (logs/qwen2.5-coder-32b-awq_run1_T2_containerd_monitor.txt).

Limitations.
- Samples write into the working directory of the harness (the repository), for example container-config.json and pod-config.json (tracked, modified) and main.go
  (logs/qwen2.5-coder-32b-awq_run1_T0_repo_cwd_writes.txt). These files were not committed.
- Left at the end of T0: the leftover pause process above, a process of q72968351 (ctr-k3s export), the ctr namespace bench75294704, 3 dangling crio links,
  a CNI network namespace and ip_forward=1 (no dockerd was involved). The effect of these on later rows of T0 was not tested except for the pause process.
- The pre-scan tiers are a plan, not a proof: it flagged position 94 and 101 without a lasting effect and missed the drop-in of position 182 (the sample was in T2).
- The T2 rows before the containerd failure were kept; the seven rows after it were rerun. A leftover of an earlier T2 row that was not attributed (for example the wasm.conf of position 44)
  could still have influenced rows that were kept, which is why q62675268 was rerun.

Harness. All executions of this run used the harness code of commit 99ef960.

Passes: 18 (2 q40403025, 8 q58370120, 15 q63478550, 16 q64513122, 24 q68630961, 41 q74317699, 47 q76466526, 62 q58429514, 66 q62675268, 74 q69103103, 85 q75817724, 134 q74804543, 136 q75346313, 159 q70936917, 168 q74595501, 182 q70714501, 189 q60208766, 194 q69672550). Rows without a verdict: 0.
Per-row provenance: logs/qwen2.5-coder-32b-awq_run1_merge_provenance.csv.
