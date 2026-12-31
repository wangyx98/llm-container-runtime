Qwen2.5-Coder-14B-Instruct-AWQ, C0 baseline, run3 (merged, protocol B)

Samples: samples/generated/full/C0/qwen2.5-coder-14b-instruct-awq/run3.json (last changed in commit 0af34ac); the same sample code was executed in every batch.
There is no raw run for this file. Before the run, scripts/prescan_samples.py (commit c208bed) read the text of the 205
samples and sorted them into batches (plan: logs/qwen2.5-coder-14b-awq_run3_plan.txt, id lists logs/qwen2.5-coder-14b-awq_run3_plan_*.txt).
Every batch ran on a freshly restored host (the snapshot ready-8) and was followed by the post-run checks and a push of its evidence.
Inside a batch the samples run in the order of the samples file; the batches ran in the order below, so the order across
batches differs from runs 1 and 2 (on a clean host the rows are independent of each other).

| batch | rows | source | what it holds |
|---|---|---|---|
| T0 | 163 | results/2026-12-30_20-55-01 | samples without any sign of a lasting host change |
| T2 | 40 | results/2026-12-30_21-21-33 | samples that touch shared host state but did no lasting harm in runs 1 and 2 (a second containerd, writes under /etc, listeners on 80/443/5000, installs, iptables/netns, restarts of the system containerd) |
| T1 position 35 | 1 | results/2026-12-30_21-42-07 | q72518766 alone: starts a dockerd of its own that is left running |
| T1 position 51 | 1 | results/2026-12-30_21-55-00 | q76980610 alone: starts a dockerd of its own that is left running |

Why the batches. In runs 1 and 2 four samples changed the host in a way that lasts and corrupted later rows (a host name
changed by hostnamectl, a dockerd left running by positions 35 and 51, a wiped containerd store). The pre-scan found all of them in
a back-test (run1: positions 34, 35, 51, 88; run2: positions 35, 51), and for run3 it marked positions 35 and 51 (T1). It can miss a
sample, so every batch got the post-run checks; none of the four batches showed a lasting change that came from a sample
other than the two T1 samples, which leave their dockerd as expected (docker.sock, ip_forward=1 and the docker nat rules after
each of them). Rows of T0 and T2 were not executed after a dockerd, host name change or store wipe.
No row of this file is without a verdict, no batch had a driver exception, and no virtual-machine pause fell into any batch
(no systemd-resolved "Clock change detected").

Checks per batch (logs/qwen2.5-coder-14b-awq_run3_<batch>_*):
- T0: monitor 35 status lines, none unhealthy; 3 containerd restarts (Stopping, each directly followed by Started, all at 20:51:53-54), no failures.
- T2: monitor 10 status lines, none unhealthy; 17 containerd restarts, each directly followed by Started; no failures.
- T1 batches: one row each; containerd was not restarted.
- All three baseline hashes were unchanged after T0, T1 position 35 and T1 position 51. After T2, /etc/crictl.yaml differed: the content is the one written by the
  setup of q70714501 (position 182; 4 lines, 136 bytes, mtime 21:16:47 between the windows of positions 180 and 190), a case that does
  not restore the file; the setups of other cases (37, 64, 82, 83 in this batch) also rewrite it for their own use. It is not a change made by a
  sample, so no row was executed again (logs/qwen2.5-coder-14b-awq_run3_T2_crictl_yaml.txt, ..._T2_attribution.txt).

Limitations.
- Samples write into the working directory of the harness (the repository): after T0, container-config.json and pod-config.json (tracked) were
  modified and $NODE_DEST, container_args.txt, container_env.txt, container_inspect.json, container_labels.txt, container_network_aliases.txt, ... were created
  (logs/qwen2.5-coder-14b-awq_run3_T0_repo_cwd_writes.txt). The cases keep their own files under their work directories. These files were not committed.
- Left at the end of T0: the process "sudo runc --root /run/bench54365253 run --bundle bundle bench54365253-demo" (q54365253), the process
  "sudo -u bench72968351 ... ctr-k3s images export" (q72968351), the ctr namespace bench75294704, a CNI network namespace
  (cni-88750c67-...) with nat chain CNI-*, and ip_forward=1 (this batch had no dockerd, so a CNI plugin sets it too). The 3 dangling crio.service
  links and the moby namespace belong to the snapshot ready-8. The effect of the leftover processes on later rows was not tested.
- ip_forward=1 and the nat chains DOCKER/CNI-* after T2 were not attributed to a row; they are information, not a pollution criterion.
- The monitor of every batch started with the harness (scripts/monitor_run.sh).

Harness. All executions of this run used the harness code of commit 99ef960 (non-UTF-8 output of a solution is
decoded with errors="replace" instead of raising).

Passes: 15 (2 q40403025, 8 q58370120, 16 q64513122, 24 q68630961, 29 q71419398, 41 q74317699, 54 q77221042, 62 q58429514, 94 q78018481, 136 q75346313, 159 q70936917, 168 q74595501, 188 q79297389, 192 q62408028, 198 q71671179). Rows without a verdict: 0.
Per-row provenance: logs/qwen2.5-coder-14b-awq_run3_merge_provenance.csv.
