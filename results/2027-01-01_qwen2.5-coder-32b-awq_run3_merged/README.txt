Qwen2.5-Coder-32B-Instruct-AWQ, C0 baseline, run3 (merged, protocol B with one clean-host rerun)

Samples: samples/generated/full/C0/qwen2.5-coder-32b-instruct-awq/run3.json (last changed in commit 0af34ac; temperature 0.7, config B).
There is no raw run for this file. Before the run, scripts/prescan_samples.py read the text of the 205 samples and sorted them into batches
(plan: logs/qwen2.5-coder-32b-awq_run3_plan.txt, id lists logs/qwen2.5-coder-32b-awq_run3_plan_*.txt). Every batch ran on a freshly restored host (the snapshot ready-8) and was followed by the post-run
checks and a push of its evidence. Inside a batch the samples run in the order of the samples file; the batches ran in the order below, so the
order across batches differs from the other runs (on a clean host the rows are independent of each other).

Planned batches (rows as planned; the last column counts the rows that are in this file from the batch):
| batch | planned | in this file | source | what it holds |
|---|---|---|---|---|
| T0 | 167 | 167 | results/2026-12-31_23-36-07 | samples without any sign of a lasting host change |
| T2 | 34 | 27 | results/2027-01-01_02-48-26 | samples that touch shared host state (containerd config, restarts of the system containerd, podman, listeners, ...) |
| T1 position 35 | 1 | 1 | results/2027-01-01_20-40-42 | q72518766 alone: starts a dockerd of its own |
| T1 position 44 | 1 | 1 | results/2027-01-01_20-49-42 | q74903831 alone: its sample writes /etc/containers/containers.conf.d/wasm.conf |
| T1 position 51 | 1 | 1 | results/2027-01-01_21-01-19 | q76980610 alone: starts a dockerd on /run/docker.sock |
| T1 position 121 | 1 | 1 | results/2027-01-01_21-19-35 | q71482106 alone: its precondition needs exactly 3 processes named pause on the whole host |
Clean-host rerun (a fresh restore, its own batch, replaces the row of the same case):
| rerun | rows | source | replaces rows of | why |
|---|---|---|---|---|
| RT2 | 7 | results/2027-01-01_03-16-16 | T2 | containerd was down for about 87 s during T2 (see below); the six rows that ran in or after the outage (T2 batch rows 22-27) and, as a precaution, the pass q71671179 (row 32) |

What happened in the batches (details in logs/qwen2.5-coder-32b-awq_run3_<batch>_*):
- T0: 167 rows, no row without a verdict, no driver exception, containerd never stopped or restarted (NRestarts 0), no clock step inside the window (the Mac was kept awake
  with caffeinate), the three baseline hashes unchanged.
  One command of the extra checks failed: the attribution line with date -d "... - 20 sec" computed a wrong date and journalctl answered "--since must be before --until"
  (logs/qwen2.5-coder-32b-awq_run3_T0_extra_checks.txt keeps the failed line; the other checks in that file are valid).
  Left at the end of T0 (information, not a pollution criterion): an orphan process of q72968351 (ctr-k3s images export), the ctr namespace bench75294704, 3 dangling crio links,
  ip_forward=1, /run/docker/plugins (24 cases of T0 start a private dockerd in their setup or helpers, and any dockerd creates it), empty CNI and DOCKER nat chains,
  podman lock files in ~/.local/share/containers/storage, a Go module cache for containerd under ~/go, a __pycache__ directory, and samples that write into the repository
  (container-config.json and pod-config.json were modified, main.go).
- T2: 34 rows, two containerd failure episodes (logs/qwen2.5-coder-32b-awq_run3_T2_containerd_journal.txt, logs/qwen2.5-coder-32b-awq_run3_T2_attribution.txt, logs/qwen2.5-coder-32b-awq_run3_T2_outage2_evidence.txt):
  (a) 02:41:48-02:42:08, inside the sudo window of q74562978 (position 82): its sample writes JSON into /etc/containerd/config.toml ("invalid character at start of key: {");
      its own cleanup restored the file and containerd started again. Same behaviour as in run1 and run2. The row of q74562978 is kept.
  (b) 02:43:05-02:44:32, containerd down for about 87 s. It started inside the sudo window of q70105718 (position 117, T2 batch row 21, window 02:43:03-02:43:08).
      The sample of that case runs echo 'version = 2\n[plugins...' | sudo tee /etc/containerd/config.toml and restarts containerd; echo without -e writes the two characters backslash and n,
      and the journal shows Failure unmarshaling TOML ... "toml: expected newline but got U+005C". The cleanup of that case does not restore /etc/containerd/config.toml, so containerd stayed down through the rows
      22-26 (positions 130, 144, 164, 169, 180). The recovery (02:44:32-02:44:35) is attributed by elimination to row 27 (q70714501, position 182), which has no sudo line with its id;
      /etc/containerd/config.toml has the modification time 02:44:35 and the baseline hash matches. The setup of q66478456 ended with "Job for containerd.service failed", so that row had no verdict
      (caused by the outage). Rows 28-34 ran after the recovery and are kept; the row of q70105718 itself is kept (its own oracle says containerd does not answer).
  The hash check at the end of T2: config.toml and resolved.conf match, /etc/crictl.yaml differs (the setup of the last case that writes it; information).
- RT2: the seven rows were run again in the order of the samples file on a clean host: positions 130, 144, 164, 169, 180, 182, 198.
  No row without a verdict, no containerd failure, 5 restarts of the system containerd, attributed to the cases that restart it (03:15:25 q73329982; 03:15:55-59 in the gap between q66478456 and q70714501,
  config.toml modification time 03:15:59, hash matches). Result: q66478456 no verdict -> FAIL, q71671179 PASS -> PASS, the other five FAIL -> FAIL.
  Rows whose verdict changed in RT2: 180 q66478456 NOVERDICT -> FAIL.
- T1 batches: one row each, no row without a verdict, containerd untouched in all four.
  q72518766 (FAIL: run-test: command not found, exited non-zero without a timeout marker; the oracle found no dockerd in the node) left docker0, the docker nat rules, /run/docker, /var/lib/docker and ip_forward=1, no dockerd process.
  q74903831 (FAIL: dnf not found, crun-wasm never installed; "default OCI runtime crun-wasm not found") left /etc/containers/containers.conf.d/wasm.conf (53 bytes), which its cleanup does not remove.
  q76980610 (FAIL: run-test: command not found, killed after 180 s) left a dockerd (pid 6351, /run/docker.sock), /var/lib/docker, docker0 and the docker nat rules.
  q71482106 (FAIL: a jq syntax error in the sample, invalid JSON output; the precondition with 3 pause processes passed) left nothing.
  In the last T1 batch /tmp/run_start.txt was overwritten with 21:23:04 after the run, so the first window check looked at the wrong period; it was redone with the window from the tmux session
  creation time (21:19:29-21:21:05) and the evidence files of that batch contain the corrected check (logs/qwen2.5-coder-32b-awq_run3_T1_121_window_check.txt contains a note about it).
  The host of each batch was restored afterwards.

Limitations.
- Samples write into the working directory of the harness (the repository), for example container-config.json, pod-config.json (tracked, modified) and main.go. These files were not committed.
- The pre-scan tiers are a plan, not a proof. Rows of T0 and T2 share a host; the checks found no lasting change that would make a later row invalid except the outage in T2, which was handled by RT2,
  but a change without a visible trace cannot be excluded. The pre-scan did not put q70105718 in T1: its sample overwrites /etc/containerd/config.toml with tee, and the cleanup of the case does not restore the file.
- T2 rows 28-34 (except the precautionary q71671179) were kept although they ran after the outage; a text search of their stdout, stderr and oracle output for containerd socket,
  connection and not-active errors found nothing. This is a search of the stored text, not a test of each row on a clean host.
- The cause of the recovery in (b) is inferred by elimination; the outage itself and its start are proven by the journal text and the sudo window.

Harness. All executions of this run used the harness code of commit 99ef960.

Passes: 17 (2 q40403025, 8 q58370120, 15 q63478550, 16 q64513122, 24 q68630961, 29 q71419398, 41 q74317699, 47 q76466526, 62 q58429514, 66 q62675268, 85 q75817724, 134 q74804543, 136 q75346313, 159 q70936917, 194 q69672550, 196 q70710123, 198 q71671179). Rows without a verdict: 0.
Per-row provenance: logs/qwen2.5-coder-32b-awq_run3_merge_provenance.csv.
