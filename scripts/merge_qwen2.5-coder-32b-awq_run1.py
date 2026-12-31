#!/usr/bin/env python3
"""Merge Qwen2.5-Coder-32B-AWQ C0 run1 (protocol B): planned batches T0/T2/T1 plus the clean-host reruns R121 and R28."""
import csv, json, os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
os.chdir(ROOT)
SAMPLES = "samples/generated/full/C0/qwen2.5-coder-32b-instruct-awq/run1.json"
L = "logs/qwen2.5-coder-32b-awq_run1_"
# planned batches: (name, results dir, id list); every id appears in exactly one of them
BASE = [("T0", "results/2026-12-30_23-28-29", L + "plan_T0.txt"),
        ("T2", "results/2026-12-31_00-18-36", L + "plan_T2.txt"),
        ("T1_35", "results/2026-12-31_00-41-23", L + "plan_T1_35.txt"),
        ("T1_51", "results/2026-12-31_00-50-41", L + "plan_T1_51.txt"),
        ("T1_94", "results/2026-12-31_00-54-27", L + "plan_T1_94.txt"),
        ("T1_101", "results/2026-12-31_00-57-31", L + "plan_T1_101.txt")]
# clean-host reruns; each row replaces the row of the same case in a planned batch
# (name, results dir, id list, the batch whose rows are replaced)
RERUN = [("R121", "results/2026-12-30_23-59-29", L + "rerun_ids_R121.txt", "T0"),
         ("R28", "results/2026-12-31_00-34-20", L + "rerun_ids_R28.txt", "T2")]
OUT = "results/2026-12-31_qwen2.5-coder-32b-awq_run1_merged"
PROV = "logs/qwen2.5-coder-32b-awq_run1_merge_provenance.csv"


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
        src[r["case_id"]] = (d, name, r, "", "")
assert set(src) == set(ids), "the planned batches do not cover the 205 samples exactly once"
assert sum(sizes.values()) == 205, sizes

rsizes = {}
for name, d, idfile, base in RERUN:
    rid = ids_of(idfile)
    f, rows = load(d)
    assert f == fields, name
    assert [r["case_id"] for r in rows] == [i for i in ids if i in set(rid)], "rerun %s: rows differ from its ids" % name
    rsizes[name] = len(rows)
    for r in rows:
        old = src[r["case_id"]]
        assert old[1] == base and old[3] == "", "rerun %s: %s was not a row of %s" % (name, r["case_id"], base)
        src[r["case_id"]] = (d, name, r, old[1], verdict(old[2]))

merged, prov = [], []
for p, cid in enumerate(ids, 1):
    d, name, row, rb, rv = src[cid]
    merged.append(row)
    prov.append((p, cid, d, name, verdict(row), rb, rv))

os.makedirs(OUT, exist_ok=True)
with open(OUT + "/results.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(merged)
with open(PROV, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["position", "case_id", "source_dir", "batch", "verdict", "replaced_batch", "replaced_verdict"])
    w.writerows(prov)

npass = [(p, c) for (p, c, d, n, v, rb, rv) in prov if v == "PASS"]
nov = [p for (p, c, d, n, v, rb, rv) in prov if v == "NOVERDICT"]
repl = [(p, c, n, v, rb, rv) for (p, c, d, n, v, rb, rv) in prov if rb]
used = {n: sum(1 for x in prov if x[3] == n) for n in [b[0] for b in BASE] + [r[0] for r in RERUN]}
changed = [(p, c, rv, v) for (p, c, n, v, rb, rv) in repl if n == 'R28' and rv != v]
readme = f"""Qwen2.5-Coder-32B-Instruct-AWQ, C0 baseline, run1 (merged, protocol B with clean-host reruns)

Samples: {SAMPLES} (last changed in commit 0af34ac); the same sample code was executed in every batch.
There is no raw run for this file. Before the run, scripts/prescan_samples.py read the text of the 205 samples and sorted
them into batches (plan: {L}plan.txt, id lists {L}plan_*.txt). Every batch ran on a freshly restored host
(the snapshot ready-8) and was followed by the post-run checks and a push of its evidence. Inside a batch the samples run in the order of the
samples file; the batches ran in the order below, so the order across batches differs from the other runs (on a clean host the rows are
independent of each other).

Planned batches (rows as planned; the last column counts the rows that are in this file from the batch):
| batch | planned | in this file | source | what it holds |
|---|---|---|---|---|
| T0 | {sizes['T0']} | {used['T0']} | {BASE[0][1]} | samples without any sign of a lasting host change |
| T2 | {sizes['T2']} | {used['T2']} | {BASE[1][1]} | samples that touch shared host state (a second containerd, writes under /etc, listeners, installs, iptables/netns, restarts of the system containerd) |
| T1 position 35 | 1 | {used['T1_35']} | {BASE[2][1]} | q72518766 alone: starts a dockerd of its own |
| T1 position 51 | 1 | {used['T1_51']} | {BASE[3][1]} | q76980610 alone: starts a dockerd on /run/docker.sock |
| T1 position 94 | 1 | {used['T1_94']} | {BASE[4][1]} | q78018481 alone: rm -rf /var/lib/containerd/shim/* (the directory does not exist on the host, so nothing was deleted: a false alarm of the pre-scan) |
| T1 position 101 | 1 | {used['T1_101']} | {BASE[5][1]} | q61738905 alone: pre-scan false alarm (dockerd and rm only appear inside echo text) |
Clean-host reruns (a fresh restore, own batch, replace the row of the same case):
| rerun | rows | source | replaces rows of | why |
|---|---|---|---|---|
| R121 | {rsizes['R121']} | {RERUN[0][1]} | T0 | position {pos['q71482106']} q71482106 had no verdict in T0 |
| R28 | {rsizes['R28']} | {RERUN[1][1]} | T2 | containerd could not start from 00:14:10 on during T2 (see below) |

What happened in the batches (details in {L}<batch>_*):
- T0: all {sizes['T0']} rows, containerd was never restarted, no driver exception. One row had no verdict: position {pos['q71482106']} q71482106, whose precondition
  needs exactly 3 processes named pause on the whole host. At the end of T0 one pause process (pid 58649, started 22:41:37, cgroup /k8s.io/...)
  was still running; it was left before position {pos['q71482106']} ran. The sample that left it is probably position {pos['q69088569']} q69088569 (its sudo window 22:41:09-22:41:43
  covers 22:41:37), which is inferred from the times, not proven. The precondition output is not stored in the result row, so that the extra process caused the failure
  is the best explanation, not a read message. Rerun R121 on a clean host: the precondition passed, the oracle failed (the script of the sample has a shell syntax error).
- T2: rows up to batch row 27 ran with a working containerd. Containerd had a TOML error between 00:11:39 and 00:11:55 (inside the window of q74562978,
  position {pos['q74562978']}) and recovered by itself at 00:11:57. The sample of q70714501 (position {pos['q70714501']}) wrote /etc/systemd/system/containerd.service.d/override.conf with ExecStartPost=/bin/chown root:testuser ...;
  the cleanup of that case deletes the user testuser but removes only a drop-in that contains --cri-socket. From 00:14:10 every start of containerd failed with
  "chown: invalid group: root:testuser" (journal evidence in {L}T2_dropin_evidence.txt). The oracle of q70714501 itself had passed before that. The seven rows after it
  (T2 batch rows 28-34) and, as a precaution, q62675268 (its setup uses podman, and /etc/containers/containers.conf.d/wasm.conf, left at 00:09:39 inside the window of q74903831 (position {pos['q74903831']}; the sample of that case writes a containers.conf, the attribution is from the time), was still there)
  were run again as R28 on a clean host. R28 had no restart or failure of containerd, no leftover, and an empty containers.conf.d.
  Verdicts of the T2 rows that changed in R28: {', '.join('%d %s %s -> %s' % x for x in changed) if changed else 'none'}.
- T1 batches: one row each. T1_35 left no dockerd process but a docker0 bridge, the docker nat rules, /var/lib/docker and ip_forward=1; T1_51 left its dockerd running (pid 6584, /run/docker.sock);
  T1_94 and T1_101 left nothing. In T1_35 the file /tmp/run_start.txt was overwritten after the run, so the time-window checks of the standard script
  looked at the wrong period; they were redone with the true window ({L}T1_35_window_check.txt).
- The standard post-run script of T2 got the run session instead of the monitor session, so its monitor line count was 0; the monitor output was taken from the tmux
  pane afterwards ({L}T2_containerd_monitor.txt).

Limitations.
- Samples write into the working directory of the harness (the repository), for example container-config.json and pod-config.json (tracked, modified) and main.go
  ({L}T0_repo_cwd_writes.txt). These files were not committed.
- Left at the end of T0: the leftover pause process above, a process of q72968351 (ctr-k3s export), the ctr namespace bench75294704, 3 dangling crio links,
  a CNI network namespace and ip_forward=1 (no dockerd was involved). The effect of these on later rows of T0 was not tested except for the pause process.
- The pre-scan tiers are a plan, not a proof: it flagged position 94 and 101 without a lasting effect and missed the drop-in of position {pos['q70714501']} (the sample was in T2).
- The T2 rows before the containerd failure were kept; the seven rows after it were rerun. A leftover of an earlier T2 row that was not attributed (for example the wasm.conf of position {pos['q74903831']})
  could still have influenced rows that were kept, which is why q62675268 was rerun.

Harness. All executions of this run used the harness code of commit 99ef960.

Passes: {len(npass)} ({', '.join('%d %s' % x for x in npass)}). Rows without a verdict: {len(nov)}.
Per-row provenance: {PROV}.
"""
open(OUT + "/README.txt", "w", encoding="utf-8").write(readme)
print("merged rows:", len(merged), "| planned:", sizes, "| rerun rows:", rsizes, "| passes:", len(npass), [p for p, c in npass], "| no-verdict:", nov)
print("replaced:", [(p, c, rb + "->" + n, rv + "->" + v) for (p, c, n, v, rb, rv) in repl])
