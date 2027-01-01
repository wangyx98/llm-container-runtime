#!/usr/bin/env python3
"""Merge Qwen2.5-Coder-32B-AWQ C0 run2 (protocol B): planned batches T0, T2 and three single-case T1 batches; no reruns were needed."""
import csv, json, os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
os.chdir(ROOT)
SAMPLES = "samples/generated/full/C0/qwen2.5-coder-32b-instruct-awq/run2.json"
L = "logs/qwen2.5-coder-32b-awq_run2_"
# planned batches: (name, results dir, id list); every id appears in exactly one of them
BASE = [("T0", "results/2026-12-31_02-23-08", L + "plan_T0.txt"),
        ("T2", "results/2026-12-31_19-48-55", L + "plan_T2.txt"),
        ("T1_35", "results/2026-12-31_21-31-37", L + "plan_T1_35.txt"),
        ("T1_51", "results/2026-12-31_21-42-48", L + "plan_T1_51.txt"),
        ("T1_121", "results/2026-12-31_21-49-41", L + "plan_T1_121.txt")]
OUT = "results/2026-12-31_qwen2.5-coder-32b-awq_run2_merged"
PROV = "logs/qwen2.5-coder-32b-awq_run2_merge_provenance.csv"


def load(d):
    with open(d + "/results.csv", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def verdict(r):
    if not (r["setup_ok"] == "True" and r["precondition_passed"] == "True"):
        return "NOVERDICT"
    return "PASS" if r["oracle_passed"] == "True" else "FAIL"


def ids_of(path):
    return [l.strip() for l in open(path) if l.strip()]


ids = [s["case_id"] for s in json.load(open(SAMPLES, encoding="utf-8"))]
assert len(ids) == 205 and len(set(ids)) == 205
pos = {c: p for p, c in enumerate(ids, 1)}
fields = None
src, sizes = {}, {}
for name, d, plan in BASE:
    plan_ids = ids_of(plan)
    f, rows = load(d)
    fields = fields or f
    assert f == fields, name
    assert [r["case_id"] for r in rows] == [i for i in ids if i in set(plan_ids)], "batch %s: rows differ from its plan" % name
    sizes[name] = len(rows)
    for r in rows:
        assert r["case_id"] not in src, "case in two batches: " + r["case_id"]
        src[r["case_id"]] = (d, name, r)
assert set(src) == set(ids), "the planned batches do not cover the 205 samples exactly once"
assert sum(sizes.values()) == 205, sizes

merged, prov = [], []
for p, cid in enumerate(ids, 1):
    d, name, row = src[cid]
    merged.append(row)
    prov.append((p, cid, d, name, verdict(row)))

os.makedirs(OUT, exist_ok=True)
with open(OUT + "/results.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(merged)
with open(PROV, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["position", "case_id", "source_dir", "batch", "verdict"])
    w.writerows(prov)

npass = [(p, c) for (p, c, d, n, v) in prov if v == "PASS"]
nov = [p for (p, c, d, n, v) in prov if v == "NOVERDICT"]
used = {n: sum(1 for x in prov if x[3] == n) for n, _, _ in BASE}
assert used == sizes, (used, sizes)
P = lambda c: pos[c]
readme = f"""Qwen2.5-Coder-32B-Instruct-AWQ, C0 baseline, run2 (merged, protocol B)

Samples: {SAMPLES} (last changed in commit 0af34ac; temperature 0.7, config B, every sample finished with finish_reason stop).
There is no raw run for this file. Before the run, scripts/prescan_samples.py read the text of the 205 samples and sorted them into batches
(plan: {L}plan.txt, id lists {L}plan_*.txt). Every batch ran on a freshly restored host (the snapshot ready-8) and was followed by the post-run
checks and a push of its evidence. Inside a batch the samples run in the order of the samples file; the batches ran in the order below, so the
order across batches differs from the other runs. All {sum(sizes.values())} rows of this file come from the planned batches; no row was rerun, because no
batch showed a no-verdict row or a lasting change that could have reached a later row.

Batches:
| batch | rows | source | what it holds |
|---|---|---|---|
| T0 | {sizes['T0']} | {BASE[0][1]} | samples without any sign of a lasting host change |
| T2 | {sizes['T2']} | {BASE[1][1]} | samples that touch shared host state (containerd config, restarts of the system containerd, podman, listeners, ...) |
| T1 position {P('q72518766')} | {sizes['T1_35']} | {BASE[2][1]} | q72518766 alone: starts a dockerd of its own |
| T1 position {P('q76980610')} | {sizes['T1_51']} | {BASE[3][1]} | q76980610 alone: starts a dockerd on /run/docker.sock |
| T1 position {P('q71482106')} | {sizes['T1_121']} | {BASE[4][1]} | q71482106 alone: its precondition needs exactly 3 processes named pause on the whole host |

What happened in the batches (details in {L}<batch>_*):
- T0: {sizes['T0']} rows, no row without a verdict, no driver exception, containerd never stopped or restarted, no clock step inside the window.
  The post-run check was made 17 hours after the run; every journal and file check was limited to the window of the batch (01:12:53-02:24:56).
  The first version of the working-directory check used the modification time of a file that had been rewritten; it was redone with time strings.
  The VM was suspended and resumed several times after the batch (7 clock steps between 02:30 and 18:29); none of them is inside the window.
  Files written in the window: config.json and main.go in the repository (samples write into the working directory) and a Go module cache
  for containerd v1.7.36 under ~/go (a sample ran go get or go mod; the cache is gone after the next restore, so later batches had no warm cache).
- T2: {sizes['T2']} rows, no row without a verdict, no driver exception. Containerd had a failure and restarts in this batch; each of them lies inside the
  sudo window of the case that caused it ({L}T2_attribution.txt):
  (a) 19:42:34-19:42:53, inside the window of q74562978 (position {P('q74562978')}): its sample wrote a line of JSON into /etc/containerd/config.toml and restarted containerd;
      containerd logged "failed to unmarshal TOML ... invalid character at start of key: {{" and failed to start 4 times (every 5 s). The cleanup of the case
      restored the config and containerd started again at 19:42:53. This is the same behaviour as in run1 (there at 00:11:39-00:11:55). Proven by the times and the journal text.
  (b) 19:42:54-19:42:56 q74595635 (position {P('q74595635')}), 19:44:31-19:44:32 q73329982 (position {P('q73329982')}), 19:45:04 q66478456 (position {P('q66478456')}), 19:45:10-19:45:11 q74592511 (position {P('q74592511')}):
      restarts of the system containerd inside the window of the case that restarts it (or stops and starts it).
  (c) 19:45:05 and 19:45:08: in the gap between q66478456 and q74592511; the only case there is q70714501 (position {P('q70714501')}), which has no sudo line with its id.
      Its sample writes /etc/containerd/config.toml and restarts containerd, and config.toml has the modification time 19:45:08. This attribution is inferred by elimination.
  The oracle output of the rows after the failure (q74595635, q66478456) shows that containerd answered at check 0; their failures are later checks. The sample of q70714501 did not write
  a drop-in with ExecStartPost in this run, so the breakdown of run1 did not repeat; /etc/systemd/system/containerd.service.d does not exist at the end.
  The monitor did not show the short failure: it samples every 120 s and NRestarts is reset by a manual restart; the journal is the evidence.
- T1 batches: one row each, no row without a verdict. q72518766 (FAIL, killed after 180 s, its dockerd used /tmp/bench72518766/home/docker.sock) left docker0,
  the docker nat rules, /run/docker and ip_forward=1. q76980610 (FAIL, run-test: command not found, killed after 180 s) left a dockerd (pid 6359, /run/docker.sock)
  and /var/lib/docker. q71482106 (FAIL: the script of the sample wrote an invalid JSON file; its precondition passed) left nothing except a changed /etc/crictl.yaml,
  which the setup of this case writes. The host of each batch was restored afterwards.

Limitations.
- Samples write into the working directory of the harness (the repository): config.json and main.go (untracked) ({L}T0_repo_cwd_writes.txt). These files were not committed.
- Left at the end of T0: a process of q72968351 (ctr-k3s images export), the ctr namespace bench75294704, 3 dangling crio links, a CNI network namespace and ip_forward=1.
  Left at the end of T2: a ctr namespace buildkit, 2 DOCKER nat rules, ip_forward=1 and a changed /etc/crictl.yaml (written by the setup of the last case that writes it).
  These were not treated as pollution; their effect on later rows of the same batch was not tested.
- The pre-scan tiers are a plan, not a proof. Rows of T0 and T2 share a host; the checks above found no lasting change that would make a later row invalid,
  but a change without a visible trace cannot be excluded.
- The pre-scan rule for systemd drop-ins did not move q70714501 to T1 (its sample in this run writes no drop-in with ExecStartPost), so it ran in T2 and its restarts are part of the T2 window.

Harness. All executions of this run used the harness code of commit 99ef960.

Passes: {len(npass)} ({', '.join('%d %s' % x for x in npass)}). Rows without a verdict: {len(nov)}.
Per-row provenance: {PROV}.
"""
open(OUT + "/README.txt", "w", encoding="utf-8").write(readme)
print("merged rows:", len(merged), "| batches:", sizes, "| passes:", len(npass), [p for p, c in npass], "| no-verdict:", nov)
