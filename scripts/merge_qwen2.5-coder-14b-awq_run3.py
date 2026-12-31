#!/usr/bin/env python3
"""Merge Qwen2.5-Coder-14B-AWQ C0 run3 (protocol B): the four batches planned by scripts/prescan_samples.py."""
import csv, json, os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
os.chdir(ROOT)
SAMPLES = "samples/generated/full/C0/qwen2.5-coder-14b-instruct-awq/run3.json"
PLAN = "logs/qwen2.5-coder-14b-awq_run3_plan_%s.txt"
BATCHES = [("T0", "results/2026-12-30_20-55-01", PLAN % "T0"),
           ("T2", "results/2026-12-30_21-21-33", PLAN % "T2"),
           ("T1_35", "results/2026-12-30_21-42-07", PLAN % "T1_35"),
           ("T1_51", "results/2026-12-30_21-55-00", PLAN % "T1_51")]
OUT = "results/2026-12-30_qwen2.5-coder-14b-awq_run3_merged"
PROV = "logs/qwen2.5-coder-14b-awq_run3_merge_provenance.csv"


def load(d):
    with open(d + "/results.csv", newline="", encoding="utf-8") as f:
        r = csv.DictReader(f)
        return r.fieldnames, list(r)


def verdict(r):
    if not (r["setup_ok"] == "True" and r["precondition_passed"] == "True"):
        return "NOVERDICT"
    return "PASS" if r["oracle_passed"] == "True" else "FAIL"


ids = [s["case_id"] for s in json.load(open(SAMPLES, encoding="utf-8"))]
assert len(ids) == 205 and len(set(ids)) == 205
fields = None
src, sizes = {}, {}
for name, d, plan in BATCHES:
    plan_ids = [l.strip() for l in open(plan) if l.strip()]
    f, rows = load(d)
    fields = fields or f
    assert f == fields, name
    # each batch runs its ids in the order of the samples file
    assert [r["case_id"] for r in rows] == [i for i in ids if i in set(plan_ids)], "batch %s: rows differ from its plan" % name
    sizes[name] = len(rows)
    for r in rows:
        assert r["case_id"] not in src, "case in two batches: " + r["case_id"]
        src[r["case_id"]] = (d, name, r)
assert set(src) == set(ids), "the batches do not cover the 205 samples exactly once"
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
readme = f"""Qwen2.5-Coder-14B-Instruct-AWQ, C0 baseline, run3 (merged, protocol B)

Samples: {SAMPLES} (last changed in commit 0af34ac); the same sample code was executed in every batch.
There is no raw run for this file. Before the run, scripts/prescan_samples.py (commit c208bed) read the text of the 205
samples and sorted them into batches (plan: logs/qwen2.5-coder-14b-awq_run3_plan.txt, id lists logs/qwen2.5-coder-14b-awq_run3_plan_*.txt).
Every batch ran on a freshly restored host (the snapshot ready-8) and was followed by the post-run checks and a push of its evidence.
Inside a batch the samples run in the order of the samples file; the batches ran in the order below, so the order across
batches differs from runs 1 and 2 (on a clean host the rows are independent of each other).

| batch | rows | source | what it holds |
|---|---|---|---|
| T0 | {sizes['T0']} | {BATCHES[0][1]} | samples without any sign of a lasting host change |
| T2 | {sizes['T2']} | {BATCHES[1][1]} | samples that touch shared host state but did no lasting harm in runs 1 and 2 (a second containerd, writes under /etc, listeners on 80/443/5000, installs, iptables/netns, restarts of the system containerd) |
| T1 position 35 | {sizes['T1_35']} | {BATCHES[2][1]} | q72518766 alone: starts a dockerd of its own that is left running |
| T1 position 51 | {sizes['T1_51']} | {BATCHES[3][1]} | q76980610 alone: starts a dockerd of its own that is left running |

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

Passes: {len(npass)} ({', '.join('%d %s' % x for x in npass)}). Rows without a verdict: {len(nov)}.
Per-row provenance: {PROV}.
"""
open(OUT + "/README.txt", "w", encoding="utf-8").write(readme)
print("merged rows:", len(merged), "| batches:", sizes, "| passes:", len(npass), [p for p, c in npass], "| no-verdict:", nov)
