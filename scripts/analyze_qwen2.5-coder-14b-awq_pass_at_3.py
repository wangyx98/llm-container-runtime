#!/usr/bin/env python3
"""Pass@3 analysis of Qwen2.5-Coder-14B-Instruct-AWQ, C0: writes docs/analysis_C0_qwen2.5-coder-14b-awq_pass_at_3.md from the three merged results.csv files.
Every number comes from the files; nothing is typed by hand."""
import csv, sys, os
from collections import OrderedDict, defaultdict

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
os.chdir(ROOT)
RUNS = OrderedDict([
    ("run1", "results/2026-12-30_qwen2.5-coder-14b-awq_run1_merged/results.csv"),
    ("run2", "results/2026-12-30_qwen2.5-coder-14b-awq_run2_merged/results.csv"),
    ("run3", "results/2026-12-30_qwen2.5-coder-14b-awq_run3_merged/results.csv")])
import json
from collections import Counter
GEN = {}
for _n in ("run1", "run2", "run3"):
    _S = json.load(open("samples/generated/full/C0/qwen2.5-coder-14b-instruct-awq/%s.json" % _n, encoding="utf-8"))
    assert len(_S) == 205
    _keys = {(x["temperature"], x["top_p"], x["gen_config_name"], x["max_tokens"]) for x in _S}
    assert len(_keys) == 1, (_n, _keys)
    GEN[_n] = (_keys.pop(), Counter(x["finish_reason"] for x in _S))
assert len({GEN[n][0] for n in GEN}) == 1
_g = GEN["run1"][0]
_cut = {n: GEN[n][1].get("length", 0) for n in GEN}
GENTXT = "temperature %s, top_p %s, config %s, max_tokens %s, one sample per case and run, 205 cases; samples cut at the token limit: %s." % (
    _g[0], _g[1], _g[2], _g[3], ", ".join("%s %d" % (n, _cut[n]) for n in GEN))
OUT = "docs/analysis_C0_qwen2.5-coder-14b-awq_pass_at_3.md"
b = lambda v: str(v).strip().lower() == "true"

data = OrderedDict()
for name, p in RUNS.items():
    rows = list(csv.DictReader(open(p, newline="", encoding="utf-8")))
    assert len(rows) == 205 and len({r["case_id"] for r in rows}) == 205, name
    data[name] = {r["case_id"]: r for r in rows}
cases = list(data["run1"].keys())
for n in data:
    assert set(data[n]) == set(cases)
cat = {c: data["run1"][c]["category"] for c in cases}
for n in data:
    assert all(data[n][c]["category"] == cat[c] for c in cases)

def st(n, c):
    """P = oracle passed and the script ended normally, Px = oracle passed but solution_executed is False, - = failed"""
    r = data[n][c]
    if not b(r["oracle_passed"]):
        return "-"
    return "P" if b(r["solution_executed"]) else "Px"

runs = list(data)
passed = {n: [c for c in cases if st(n, c) != "-"] for n in runs}
normal = {n: [c for c in cases if st(n, c) == "P"] for n in runs}
solved = [c for c in cases if any(st(n, c) != "-" for n in runs)]
solved_norm = [c for c in cases if any(st(n, c) == "P" for n in runs)]
k_of = {c: sum(1 for n in runs if st(n, c) != "-") for c in cases}
kn_of = {c: sum(1 for n in runs if st(n, c) == "P") for c in cases}
N = len(cases)
pct = lambda a, d=N: "%.1f%%" % (100.0 * a / d)
mean1 = sum(len(passed[n]) for n in runs) / 3.0
mean1n = sum(len(normal[n]) for n in runs) / 3.0

L = ["# Pass@3 analysis: Qwen2.5-Coder-14B-Instruct-AWQ, C0 baseline", "",
     "Written by scripts/analyze_qwen2.5-coder-14b-awq_pass_at_3.py from the three official merged results files (run1, run2, run3; the rows of runs 1 and 2 after the first host-changing sample were executed again on a clean host, run3 ran in protocol-B batches, "
     "see the README.txt of each merged folder). Every number below is computed from those files.", "",
     "Files: " + "; ".join("%s: `%s`" % (n, p) for n, p in RUNS.items()) + ".",
     "Sampling (read from the sample files): " + GENTXT + " The three runs are independent attempts of the same model.", "",
     "## Headline", "",
     "| | run1 | run2 | run3 | mean of 3 runs | pass@3 (at least one run) |", "|---|---|---|---|---|---|",
     "| oracle passed (plain pass@1) | %s | %s | %s | %.1f/%d = %s | %d/%d = %s |" % (
         *[("%d/%d = %s" % (len(passed[n]), N, pct(len(passed[n])))) for n in runs], mean1, N, pct(mean1), len(solved), N, pct(len(solved))),
     "| oracle passed and the script ended normally (finish-normally) | %s | %s | %s | %.1f/%d = %s | %d/%d = %s |" % (
         *[("%d/%d = %s" % (len(normal[n]), N, pct(len(normal[n])))) for n in runs], mean1n, N, pct(mean1n), len(solved_norm), N, pct(len(solved_norm))), "",
     "- With exactly three runs, pass@3 is the share of cases solved by at least one run, which equals the estimator of `compute_pass_at_3.py` (output kept in `logs/full_qwen2.5-coder-14b-awq_pass_at_3.txt`, by category in `logs/full_qwen2.5-coder-14b-awq_pass_at_3_by_category.txt`).",
     "- The `--strict` count (setup and precondition ok) equals the plain count in every run: no row of the merged files is without a verdict.",
     "- pass@3 is oracle-selected coverage: the oracle picks the winning run, so it is an upper bound of what a system without an oracle could reach; pass@1 is the single-answer figure.",
     "- 'finish-normally' is not the `--strict` flag: it also requires `solution_executed` (the script returned with exit status 0 before the 180 s timeout). The audits (docs/audit_C0_qwen2.5-coder-14b-awq_run{1,2,3}.md) found no false positive among the %d passing rows; the rows that do not finish normally have the right end state." % sum(len(passed[n]) for n in runs), ""]

dist = OrderedDict((k, [c for c in cases if k_of[c] == k]) for k in (3, 2, 1, 0))
L += ["## How often a case is solved", "", "| runs that solved the case | cases | share of 205 |", "|---|---|---|"]
for k, cs in dist.items():
    L.append("| %d of 3 | %d | %s |" % (k, len(cs), pct(len(cs))))
L += ["", "- Solved in every run: %d cases. Solved in one or two runs only: %d cases (sampling variance: a different sample of the same model solves them or not). Never solved: %d cases." % (
    len(dist[3]), len(dist[2]) + len(dist[1]), len(dist[0])),
    "- pass@3 (%s) is higher than the mean pass@1 (%s) by %.1f percentage points, and all of the gain comes from the %d cases that were solved in one or two runs." % (
        pct(len(solved)), pct(mean1), 100.0 * (len(solved) - mean1) / N, len(dist[2]) + len(dist[1])), "",
     "## The %d cases that were solved at least once" % len(solved), "",
     "P = oracle passed and the script ended normally; Px = oracle passed, but the script did not end normally (timeout or non-zero exit); - = failed.", "",
     "| case | category | run1 | run2 | run3 | runs solved |", "|---|---|---|---|---|---|"]
for c in sorted(solved, key=lambda x: (-k_of[x], cat[x], x)):
    L.append("| %s | %s | %s | %s | %s | %d |" % (c, cat[c], *[st(n, c) for n in runs], k_of[c]))

L += ["", "## By category", "",
      "| category | cases | run1 | run2 | run3 | mean pass@1 | solved at least once | pass@3 |", "|---|---|---|---|---|---|---|---|"]
by = defaultdict(list)
for c in cases:
    by[cat[c]].append(c)
for g in sorted(by):
    cs = by[g]
    per = [sum(1 for c in cs if st(n, c) != "-") for n in runs]
    s = sum(1 for c in cs if k_of[c] > 0)
    L.append("| %s | %d | %d | %d | %d | %.1f%% | %d | %.1f%% |" % (g, len(cs), *per, 100.0 * sum(per) / 3 / len(cs), s, 100.0 * s / len(cs)))
L += ["", "pass@1 columns are counts of passed cases; the mean pass@1 and pass@3 are shares of the cases of the category.", ""]

onlys = {n: [c for c in cases if st(n, c) != "-" and k_of[c] == 1] for n in runs}
L += ["## Cases that only one run solved", "",
      "| run | cases solved by this run only |", "|---|---|"]
for n in runs:
    L.append("| %s | %s |" % (n, ", ".join("%s (%s)" % (c, st(n, c)) for c in onlys[n]) or "none"))
L += ["", "## Reading notes", "",
      "- %d cases are solved in every run (%d of them with a normal exit in every run); %d cases are solved in one or two runs only; %d cases are not solved in any of the three runs." % (
          len(dist[3]), sum(1 for c in cases if kn_of[c] == 3), len(dist[2]) + len(dist[1]), len(dist[0])),
      "- The union of the three runs has %d cases more than the best single run (%d): the runs differ in a few cases only." % (
          len(solved) - max(len(passed[n]) for n in runs), max(len(passed[n]) for n in runs)),
      "- No row of the three merged files is without a verdict. Host problems found during the runs (samples that changed the host, virtual-machine pauses) were attributed and the rows that could have been affected were run again on a clean host; "
      "the README.txt of each merged folder lists them. This does not prove that no failure was influenced by the host.",
      "- The failure kinds of every run (script did not exit normally versus oracle failed) are in docs/results_C0_qwen2.5-coder-14b-awq.md; why the solutions fail has not been analysed in this document.", ""]
open(OUT, "w", encoding="utf-8").write("\n".join(L))
print("wrote", OUT, "| passed:", {n: len(passed[n]) for n in runs}, "| normal:", {n: len(normal[n]) for n in runs}, "| pass@3:", len(solved), "| pass@3 normal:", len(solved_norm),
      "| dist:", {k: len(v) for k, v in dist.items()})
