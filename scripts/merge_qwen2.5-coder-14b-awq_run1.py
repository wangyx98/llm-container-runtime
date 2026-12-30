#!/usr/bin/env python3
"""Merge Qwen2.5-Coder-14B-AWQ C0 run1: raw positions 1-31 + clean-host reruns (X, Y34, Y51, Y88)."""
import csv, json, os, sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
os.chdir(ROOT)
SAMPLES = "samples/generated/full/C0/qwen2.5-coder-14b-instruct-awq/run1.json"
RAW = "results/2026-12-30_00-34-15"
X = "results/2026-12-30_02-19-42"
Y = {34: ("results/2026-12-30_02-42-54", "q72120811"),
     51: ("results/2026-12-30_02-53-02", "q76980610"),
     88: ("results/2026-12-30_03-07-18", "q76435593")}
OUT = "results/2026-12-30_qwen2.5-coder-14b-awq_run1_merged"
PROV = "logs/qwen2.5-coder-14b-awq_run1_merge_provenance.csv"
KEEP_RAW = 31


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
fields, raw = load(RAW)
assert [r["case_id"] for r in raw] == ids, "raw order differs from the samples file"
fx, xr = load(X)
assert fx == fields
exp_x = [i for p, i in enumerate(ids, 1) if p > KEEP_RAW and p not in Y]
assert len(exp_x) == 171
assert [r["case_id"] for r in xr] == exp_x, "batch X rows differ from the expected positions"
src = {}
for r in xr:
    src[r["case_id"]] = (X, r)
for p, (d, cid) in Y.items():
    fy, yr = load(d)
    assert fy == fields and len(yr) == 1 and yr[0]["case_id"] == cid == ids[p - 1], (p, d)
    src[cid] = (d, yr[0])

merged, prov = [], []
for p, cid in enumerate(ids, 1):
    base = raw[p - 1]
    if p <= KEEP_RAW:
        d, row = RAW, base
    else:
        d, row = src[cid]
    assert row["case_id"] == cid
    merged.append(row)
    prov.append((p, cid, d, verdict(base), verdict(row)))
assert len(merged) == 205

os.makedirs(OUT, exist_ok=True)
with open(OUT + "/results.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(merged)
with open(PROV, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["position", "case_id", "source_dir", "base_verdict", "merged_verdict"])
    w.writerows(prov)

diff = [(p, c, b, m) for (p, c, d, b, m) in prov if b != m]
pf = [(p, c, b, m) for (p, c, b, m) in diff if {b, m} == {"PASS", "FAIL"}]
nov_m = [p for (p, c, d, b, m) in prov if m == "NOVERDICT"]
npass_raw = sum(1 for x in prov if x[3] == "PASS")
npass_m = sum(1 for x in prov if x[4] == "PASS")
raw_nov = [(p, c) for (p, c, d, b, m) in prov if b == "NOVERDICT"]


def fmt(rows):
    return "\n".join("- position %d (%s): %s -> %s" % r for r in rows) if rows else "- none"


readme = f"""Qwen2.5-Coder-14B-Instruct-AWQ, C0 baseline, run1 (merged)

Base file: {RAW}/results.csv (the raw run, 205 rows; it stays unchanged in the repo).
Samples: {SAMPLES} (last changed in commit 0af34ac); the same sample code was executed in every source.

Positions 1-31 (31 rows) are the rows of the base file. The other 174 rows are executions of the same sample code on a
clean host (the snapshot ready-8, restored before each batch):

| source | rows |
|---|---|
| {X} | 171 rows: positions 32-205 except 34, 51 and 88 |
| {Y[34][0]} | 1 row: position 34 (q72120811) |
| {Y[51][0]} | 1 row: position 51 (q76980610) |
| {Y[88][0]} | 1 row: position 88 (q76435593) |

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
  (position 201). Left at the end of the batch {X}: the crictl load and the xargs/ctr processes, and the ctr
  namespace bench75294704. The 3 dangling crio.service links and the moby namespace belong to the snapshot ready-8.
  All baseline configuration hashes were unchanged after every batch.
- The batch {X} has no containerd monitor (the monitor session was closed by mistake after the run). The service
  is documented by the journal only: 16 Stopping lines, each directly followed by Started, no failures, no clock steps
  (logs/qwen2.5-coder-14b-awq_run1_rerun_X_containerd_journal.txt). The batches of positions 34, 51 and 88 (one row each)
  were run without a monitor; their post-run checks show no restart, no failure and no clock step.
- The base run had a monitor: 46 status lines, none unhealthy; 17 containerd restarts, each directly followed by
  Started; 7 rows without a verdict (positions: {', '.join(str(p) for p, c in raw_nov)}).

Harness. All executions of this run used the harness code of commit 99ef960 (non-UTF-8 output of a solution is
decoded with errors="replace" instead of raising).

Rows whose verdict differs from the base file (all other rows keep their verdict):
{fmt(diff)}

Rows that changed between PASS and FAIL:
{fmt(pf)}
Passes: {npass_raw} in the base file, {npass_m} in the merged file. Rows without a verdict in the merged file: {len(nov_m)}.
Per-row provenance: {PROV}.
"""
open(OUT + "/README.txt", "w", encoding="utf-8").write(readme)
print("merged rows:", len(merged), "| passes raw/merged:", npass_raw, npass_m, "| no-verdict merged:", nov_m)
print("verdict differences:", len(diff), "| PASS<->FAIL:", len(pf))
for r in diff: print("  ", r)
