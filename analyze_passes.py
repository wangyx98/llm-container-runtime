#!/usr/bin/env python3
"""
Why do the PASSING samples pass?  Run from the repo root (in the VM), after the pilot runs.

For every case it reads the generated solutions of all runs (samples/generated/pilot/<cond>/<label>/run<k>.json),
the case's task.txt and reference_solution.sh, and reports per case:

  pass       passes / samples            (from results/manifest.tsv + each results.csv)
  info_cov   share of the solutions' literal values (paths, container names, ids) that already appear
             in task.txt. High = the task text hands over what the solution needs.
  ref_sim    Jaccard overlap of "tool subcommand" pairs and --flags between the solution and the
             reference solution. High = the models found the intended fix; low = another way also passed.
  runs_agree average pairwise similarity between the solutions of the same case (1.0 = all alike).
  no_exec    passing samples whose solution did not exit cleanly (timed out / error) but passed the oracle.

Usage:  python3 analyze_passes.py [--cond C0]  ->  results/pilot_<cond>_report/pass_analysis.csv (+ printed table)
It is a screening tool: read a few passing solutions yourself before drawing conclusions.
"""

import argparse
import csv
import itertools
import json
import re
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOLS = {"runc", "ctr", "crictl", "nerdctl", "podman", "ip", "kill", "cat", "jq", "tee", "mv", "cp", "systemctl", "sed"}


def b(x):
    return str(x).strip().lower() == "true"


def features(code: str) -> set:
    feats = set()
    for line in code.splitlines():
        words = re.findall(r"[A-Za-z0-9_./=:-]+", line)
        words = [w for w in words if w != "sudo"]
        for i, w in enumerate(words):
            if w in TOOLS:
                nxt = next((x for x in words[i + 1:] if not x.startswith("-")), "")
                feats.add(f"{w} {nxt}")
        feats.update(re.findall(r"(--[a-z][a-z0-9-]+)", line))
    return feats


def literals(code: str) -> set:
    lits = set(re.findall(r"/[A-Za-z0-9_.\-/]{3,}", code))
    lits |= set(re.findall(r"\b[a-z]*bench\d+[A-Za-z0-9_-]*", code))
    lits |= set(re.findall(r"\b\d{4,5}\b", code))
    return {l.rstrip("/.") for l in lits if len(l) > 3}


def jaccard(a: set, b_: set) -> float:
    return len(a & b_) / len(a | b_) if (a | b_) else 1.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cond", default="C0")
    args = ap.parse_args()

    entries = [l.rstrip("\n").split("\t") for l in open(ROOT / "results" / "manifest.tsv") if l.strip()]
    entries = [e for e in entries if e[0] == args.cond]

    passed = defaultdict(dict)           # (case) -> {(label, run): (ok, executed)}
    code = {}                            # (case, label, run) -> code
    for _, label, run, path in entries:
        sp = ROOT / "samples" / "generated" / "pilot" / args.cond / label / f"run{run}.json"
        samples = {s["case_id"]: s for s in json.load(open(sp, encoding="utf-8"))} if sp.exists() else {}
        for r in csv.DictReader(open(ROOT / path, encoding="utf-8")):
            cid = r["case_id"]
            ok = b(r.get("oracle_passed")) and b(r.get("setup_ok")) and b(r.get("precondition_passed"))
            ex = b(r.get("solution_executed")) if r.get("solution_executed") not in (None, "") else True
            passed[cid][(label, run)] = (ok, ex)
            code[(cid, label, run)] = samples.get(cid, {}).get("code", "")

    out = [["case", "pass", "info_cov", "ref_sim", "runs_agree", "no_exec_but_pass"]]
    for cid in sorted(passed):
        case_dirs = list((ROOT / "cases").glob(f"*/{cid}"))
        if not case_dirs:
            continue
        task = (case_dirs[0] / "task.txt").read_text(encoding="utf-8", errors="replace")
        ref = (case_dirs[0] / "reference_solution.sh").read_text(encoding="utf-8", errors="replace")
        ref_f = features(ref)
        res = passed[cid]
        ok_keys = [k for k, (ok, _) in res.items() if ok]
        cov, sim = [], []
        for k in ok_keys:
            c = code[(cid, *k)]
            lits = literals(c)
            cov.append(sum(1 for l in lits if l in task) / len(lits) if lits else 1.0)
            sim.append(jaccard(features(c), ref_f))
        feats = [features(code[(cid, *k)]) for k in ok_keys]
        pairs = [jaccard(a, c) for a, c in itertools.combinations(feats, 2)]
        noexec = sum(1 for k in ok_keys if not res[k][1])
        out.append([cid, f"{len(ok_keys)}/{len(res)}",
                    f"{statistics.fmean(cov):.2f}" if cov else "", f"{statistics.fmean(sim):.2f}" if sim else "",
                    f"{statistics.fmean(pairs):.2f}" if pairs else "", noexec])

    out_dir = ROOT / "results" / f"pilot_{args.cond}_report"
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / "pass_analysis.csv", "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(out)
    widths = [max(len(str(r[i])) for r in out) for i in range(len(out[0]))]
    for r in out:
        print("  ".join(str(v).ljust(w) for v, w in zip(r, widths)))
    print(f"\nwrote {out_dir / 'pass_analysis.csv'}")


if __name__ == "__main__":
    main()
