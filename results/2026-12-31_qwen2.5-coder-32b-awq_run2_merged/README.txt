Qwen2.5-Coder-32B-Instruct-AWQ, C0 baseline, run2 (merged, protocol B)

Samples: samples/generated/full/C0/qwen2.5-coder-32b-instruct-awq/run2.json (last changed in commit 0af34ac; temperature 0.7, config B, every sample finished with finish_reason stop).
There is no raw run for this file. Before the run, scripts/prescan_samples.py read the text of the 205 samples and sorted them into batches
(plan: logs/qwen2.5-coder-32b-awq_run2_plan.txt, id lists logs/qwen2.5-coder-32b-awq_run2_plan_*.txt). Every batch ran on a freshly restored host (the snapshot ready-8) and was followed by the post-run
checks and a push of its evidence. Inside a batch the samples run in the order of the samples file; the batches ran in the order below, so the
order across batches differs from the other runs. All 205 rows of this file come from the planned batches; no row was rerun, because no
batch showed a no-verdict row or a lasting change that could have reached a later row.

Batches:
| batch | rows | source | what it holds |
|---|---|---|---|
| T0 | 167 | results/2026-12-31_02-23-08 | samples without any sign of a lasting host change |
| T2 | 35 | results/2026-12-31_19-48-55 | samples that touch shared host state (containerd config, restarts of the system containerd, podman, listeners, ...) |
| T1 position 35 | 1 | results/2026-12-31_21-31-37 | q72518766 alone: starts a dockerd of its own |
| T1 position 51 | 1 | results/2026-12-31_21-42-48 | q76980610 alone: starts a dockerd on /run/docker.sock |
| T1 position 121 | 1 | results/2026-12-31_21-49-41 | q71482106 alone: its precondition needs exactly 3 processes named pause on the whole host |

What happened in the batches (details in logs/qwen2.5-coder-32b-awq_run2_<batch>_*):
- T0: 167 rows, no row without a verdict, no driver exception, containerd never stopped or restarted, no clock step inside the window.
  The post-run check was made 17 hours after the run; every journal and file check was limited to the window of the batch (01:12:53-02:24:56).
  The first version of the working-directory check used the modification time of a file that had been rewritten; it was redone with time strings.
  The VM was suspended and resumed several times after the batch (7 clock steps between 02:30 and 18:29); none of them is inside the window.
  Files written in the window: config.json and main.go in the repository (samples write into the working directory) and a Go module cache
  for containerd v1.7.36 under ~/go (a sample ran go get or go mod; the cache is gone after the next restore, so later batches had no warm cache).
- T2: 35 rows, no row without a verdict, no driver exception. Containerd had a failure and restarts in this batch; each of them lies inside the
  sudo window of the case that caused it (logs/qwen2.5-coder-32b-awq_run2_T2_attribution.txt):
  (a) 19:42:34-19:42:53, inside the window of q74562978 (position 82): its sample wrote a line of JSON into /etc/containerd/config.toml and restarted containerd;
      containerd logged "failed to unmarshal TOML ... invalid character at start of key: {" and failed to start 4 times (every 5 s). The cleanup of the case
      restored the config and containerd started again at 19:42:53. This is the same behaviour as in run1 (there at 00:11:39-00:11:55). Proven by the times and the journal text.
  (b) 19:42:54-19:42:56 q74595635 (position 83), 19:44:31-19:44:32 q73329982 (position 164), 19:45:04 q66478456 (position 180), 19:45:10-19:45:11 q74592511 (position 184):
      restarts of the system containerd inside the window of the case that restarts it (or stops and starts it).
  (c) 19:45:05 and 19:45:08: in the gap between q66478456 and q74592511; the only case there is q70714501 (position 182), which has no sudo line with its id.
      Its sample writes /etc/containerd/config.toml and restarts containerd, and config.toml has the modification time 19:45:08. This attribution is inferred by elimination.
  The oracle output of the rows after the failure (q74595635, q66478456) shows that containerd answered at check 0; their failures are later checks. The sample of q70714501 did not write
  a drop-in with ExecStartPost in this run, so the breakdown of run1 did not repeat; /etc/systemd/system/containerd.service.d does not exist at the end.
  The monitor did not show the short failure: it samples every 120 s and NRestarts is reset by a manual restart; the journal is the evidence.
- T1 batches: one row each, no row without a verdict. q72518766 (FAIL, killed after 180 s, its dockerd used /tmp/bench72518766/home/docker.sock) left docker0,
  the docker nat rules, /run/docker and ip_forward=1. q76980610 (FAIL, run-test: command not found, killed after 180 s) left a dockerd (pid 6359, /run/docker.sock)
  and /var/lib/docker. q71482106 (FAIL: the script of the sample wrote an invalid JSON file; its precondition passed) left nothing except a changed /etc/crictl.yaml,
  which the setup of this case writes. The host of each batch was restored afterwards.

Limitations.
- Samples write into the working directory of the harness (the repository): config.json and main.go (untracked) (logs/qwen2.5-coder-32b-awq_run2_T0_repo_cwd_writes.txt). These files were not committed.
- Left at the end of T0: a process of q72968351 (ctr-k3s images export), the ctr namespace bench75294704, 3 dangling crio links, a CNI network namespace and ip_forward=1.
  Left at the end of T2: a ctr namespace buildkit, 2 DOCKER nat rules, ip_forward=1 and a changed /etc/crictl.yaml (written by the setup of the last case that writes it).
  These were not treated as pollution; their effect on later rows of the same batch was not tested.
- The pre-scan tiers are a plan, not a proof. Rows of T0 and T2 share a host; the checks above found no lasting change that would make a later row invalid,
  but a change without a visible trace cannot be excluded.
- The pre-scan rule for systemd drop-ins did not move q70714501 to T1 (its sample in this run writes no drop-in with ExecStartPost), so it ran in T2 and its restarts are part of the T2 window.

Harness. All executions of this run used the harness code of commit 99ef960.

Passes: 18 (2 q40403025, 8 q58370120, 15 q63478550, 16 q64513122, 17 q65650082, 24 q68630961, 41 q74317699, 47 q76466526, 56 q77663923, 62 q58429514, 66 q62675268, 74 q69103103, 85 q75817724, 134 q74804543, 136 q75346313, 159 q70936917, 189 q60208766, 194 q69672550). Rows without a verdict: 0.
Per-row provenance: logs/qwen2.5-coder-32b-awq_run2_merge_provenance.csv.
