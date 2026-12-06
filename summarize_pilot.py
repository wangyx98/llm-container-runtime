#!/usr/bin/env python3
"""
Summarize the pilot runs listed in results/manifest.tsv into tables for a report.

Reads  results/manifest.tsv          condition <TAB> label <TAB> run <TAB> results.csv
       each results.csv              (run_benchmark.py output)
       samples/generated/pilot/<condition>/<label>/run<k>.json   (generation metadata + code)

Writes results/pilot_<COND>_report/
       report.md      the tables below, ready to paste
       per_run.csv    pass count per (model, run)
       per_case.csv   one row per case: category, 3 runs x 2 models
       failures.csv   one row per failed (model, run, case): automatic reason, first failing
                      oracle check, last stderr line, the model's code; empty manual_label column

Usage (from the repo root, in the VM):
    python3 summarize_pilot.py                 # condition C0
    python3 summarize_pilot.py --cond C1
    python3 summarize_pilot.py --no-strict     # do not require setup_ok / precondition_passed

pass@k is the unbiased estimator of Chen et al. (2021), the same one compute_pass_at_*.py use.
Confidence intervals: bootstrap over CASES (10,000 resamples, fixed seed), 95 %.
The "automatic reason" is only the stage at which the sample failed. It is NOT the E/K/R/O
failure factor: fill the manual_label column of failures.csv for that.
"""

import argparse
import csv
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent


def b(value) -> bool:
    return str(value).strip().lower() == "true"


def pass_at_k(n: int, c: int, k: int) -> float:
    if n - c < k:
        return 1.0
    miss = 1.0
    for i in range(n - c + 1, n + 1):
        miss *= 1.0 - k / i
    return 1.0 - miss


def first_col(row: dict, prefix: str) -> str:
    for key, value in row.items():
        if key and key.startswith(prefix) and value:
            return value
    return ""


def first_failed_check(oracle_output: str) -> str:
    for line in oracle_output.splitlines():
        if "FAIL" in line:
            return line.strip()
    lines = [ln.strip() for ln in oracle_output.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def last_line(text: str) -> str:
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    return lines[-1][:300] if lines else ""


def load_samples(cond: str, label: str, run: str) -> dict:
    path = REPO_ROOT / "samples" / "generated" / "pilot" / cond / label / f"run{run}.json"
    if not path.exists():
        return {}
    return {s["case_id"]: s for s in json.load(open(path, encoding="utf-8"))}


def md_table(headers, rows) -> str:
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def pct(x) -> str:
    return f"{100 * x:.1f}%"


def bootstrap(per_case: dict, k: int, n_boot: int = 10000, seed: int = 0):
    """per_case: {case: [passed, passed, ...]} -> (lo, hi) for pass@k, resampling cases."""
    cases = list(per_case)
    vals = {c: pass_at_k(len(v), sum(v), k) for c, v in per_case.items()}
    rng = random.Random(seed)
    stats = sorted(statistics.fmean(vals[rng.choice(cases)] for _ in cases) for _ in range(n_boot))
    return stats[int(0.025 * n_boot)], stats[int(0.975 * n_boot) - 1]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cond", default="C0")
    ap.add_argument("--manifest", default=str(REPO_ROOT / "results" / "manifest.tsv"))
    ap.add_argument("--no-strict", action="store_true")
    args = ap.parse_args()
    strict = not args.no_strict

    entries = [ln.rstrip("\n").split("\t") for ln in open(args.manifest, encoding="utf-8") if ln.strip()]
    entries = [e for e in entries if e[0] == args.cond]
    if not entries:
        raise SystemExit(f"no {args.cond} rows in {args.manifest}")

    # data[label][case] = {run: passed};  info[(label, run, case)] = row + sample
    data = defaultdict(lambda: defaultdict(dict))
    category, info, run_ids = {}, {}, defaultdict(list)
    for _, label, run, path in entries:
        samples = load_samples(args.cond, label, run)
        run_ids[label].append(run)
        for row in csv.DictReader(open(REPO_ROOT / path, encoding="utf-8")):
            ok = b(row.get("oracle_passed"))
            if strict:
                ok = ok and b(row.get("setup_ok")) and b(row.get("precondition_passed"))
            cid = row["case_id"]
            data[label][cid][run] = ok
            category[cid] = row.get("category") or "unknown"
            info[(label, run, cid)] = (row, samples.get(cid, {}), ok)

    labels = sorted(data)
    cases = sorted(category)
    out_dir = REPO_ROOT / "results" / f"pilot_{args.cond}_report"
    out_dir.mkdir(parents=True, exist_ok=True)
    md = [f"# Pilot {args.cond}: results of {len(cases)} cases\n",
          f"Strict mode: {'on (oracle_passed AND setup_ok AND precondition_passed)' if strict else 'off'}. "
          f"pass@k: unbiased estimator; 95% CI: bootstrap over cases.\n"]

    # ---- Table 1: pass@1 / pass@3 per model
    rows, t1 = [], []
    for lab in labels:
        per_case = {c: [data[lab][c][r] for r in sorted(data[lab][c])] for c in cases if c in data[lab]}
        n_runs = sorted({len(v) for v in per_case.values()})
        p1 = statistics.fmean(pass_at_k(len(v), sum(v), 1) for v in per_case.values())
        k3 = [pass_at_k(len(v), sum(v), 3) for v in per_case.values() if len(v) >= 3]
        p3 = statistics.fmean(k3) if k3 else None
        lo1, hi1 = bootstrap(per_case, 1)
        cell3 = "n/a"
        if p3 is not None:
            lo3, hi3 = bootstrap({c: v for c, v in per_case.items() if len(v) >= 3}, 3)
            cell3 = f"{pct(p3)} [{pct(lo3)}, {pct(hi3)}]"
        rows.append([lab, len(per_case), "/".join(map(str, n_runs)), f"{pct(p1)} [{pct(lo1)}, {pct(hi1)}]", cell3])
        t1.append((lab, p1, p3))
    md += ["## Table 1. pass@1 and pass@3 per model\n",
           md_table(["model", "cases", "runs", "pass@1 [95% CI]", "pass@3 [95% CI]"], rows), ""]

    # ---- Table 2: per run
    rows, per_run_csv = [], [["model", "run", "passed", "cases", "pass_rate"]]
    for lab in labels:
        for r in sorted(run_ids[lab]):
            vals = [data[lab][c][r] for c in cases if r in data[lab].get(c, {})]
            rows.append([lab, f"run{r}", f"{sum(vals)}/{len(vals)}", pct(sum(vals) / len(vals))])
            per_run_csv.append([lab, r, sum(vals), len(vals), f"{sum(vals) / len(vals):.4f}"])
    md += ["## Table 2. passes per run (run-to-run spread)\n", md_table(["model", "run", "passed", "pass rate"], rows), ""]

    # ---- Table 3: per category
    cats = sorted(set(category.values()))
    rows = []
    for cat in cats:
        row = [cat, sum(1 for c in cases if category[c] == cat)]
        for lab in labels:
            pc = [[data[lab][c][r] for r in sorted(data[lab][c])] for c in cases if category[c] == cat and c in data[lab]]
            p1 = statistics.fmean(pass_at_k(len(v), sum(v), 1) for v in pc)
            p3 = statistics.fmean(pass_at_k(len(v), sum(v), 3) for v in pc if len(v) >= 3) if any(len(v) >= 3 for v in pc) else None
            row += [pct(p1), pct(p3) if p3 is not None else "n/a"]
        rows.append(row)
    heads = ["category", "cases"] + [f"{lab} {m}" for lab in labels for m in ("pass@1", "pass@3")]
    md += ["## Table 3. by category\n", md_table(heads, rows), ""]

    # ---- Table 5: per-case matrix
    rows, case_csv = [], [["case_id", "category"] + [f"{lab}_run{r}" for lab in labels for r in sorted(run_ids[lab])]]
    for c in cases:
        cells, raw = [], []
        for lab in labels:
            for r in sorted(run_ids[lab]):
                v = data[lab].get(c, {}).get(r)
                cells.append("PASS" if v else "FAIL" if v is not None else "-")
                raw.append(cells[-1])
        rows.append([c, category[c]] + cells)
        case_csv.append([c, category[c]] + raw)
    heads = ["case", "category"] + [f"{lab.split('-')[0]} r{r}" for lab in labels for r in sorted(run_ids[lab])]
    md += ["## Table 4. per-case results (all runs)\n", md_table(heads, rows), ""]

    unsolved = {lab: [c for c in cases if not any(data[lab].get(c, {}).values())] for lab in labels}
    both = sorted(set.intersection(*[set(v) for v in unsolved.values()])) if unsolved else []
    md += ["## Cases not solved in any run\n"] + [f"- {lab}: {', '.join(v) or 'none'}" for lab, v in unsolved.items()]
    md += [f"- unsolved by every model: {', '.join(both) or 'none'}", ""]

    # ---- failures
    fail_csv = [["model", "run", "case_id", "category", "automatic_reason", "finish_reason", "timed_out",
                 "first_failed_oracle_check", "last_stderr_line", "error_message", "model_code", "manual_label"]]
    reason_counts = defaultdict(lambda: defaultdict(int))
    for (lab, r, cid), (row, sample, ok) in sorted(info.items()):
        if ok:
            continue
        stderr = first_col(row, "solution_stderr")
        timed_out = "[TIMEOUT]" in stderr
        finish = sample.get("finish_reason") or ""
        if row.get("setup_ok") not in (None, "") and not b(row.get("setup_ok")):
            reason = "harness: setup failed"
        elif row.get("precondition_passed") not in (None, "") and not b(row.get("precondition_passed")):
            reason = "harness: precondition failed"
        elif finish == "length":
            reason = "generation: cut off by max_tokens"
        elif sample.get("code_was_fenced") is False:
            reason = "generation: no code block"
        elif row.get("solution_executed") not in (None, "") and not b(row.get("solution_executed")):
            reason = "solution timed out" if timed_out else "solution exited with an error"
        else:
            reason = "solution ran, oracle check failed"
        reason_counts[lab][reason] += 1
        fail_csv.append([lab, r, cid, category[cid], reason, finish, timed_out,
                         first_failed_check(first_col(row, "oracle_output")), last_line(stderr),
                         (row.get("error_message") or "")[:300], sample.get("code", ""), ""])

    all_reasons = sorted({k for v in reason_counts.values() for k in v})
    rows = [[reason] + [reason_counts[lab].get(reason, 0) for lab in labels] for reason in all_reasons]
    md += ["## Table 5. failed samples by automatic reason (stage at which the sample failed)\n",
           md_table(["automatic reason"] + labels, rows) if rows else "no failures", "",
           "_This is not the E/K/R/O factor: see failures.csv, column manual_label._\n"]

    md += ["## Failed samples: first failing oracle check\n"]
    shown = defaultdict(list)
    for rec in fail_csv[1:]:
        shown[(rec[2], rec[3])].append(rec)
    rows = []
    for (cid, cat), recs in sorted(shown.items()):
        for rec in recs:
            rows.append([cid, rec[0][:10], f"run{rec[1]}", rec[4], rec[7][:110].replace("|", "/")])
    md += [md_table(["case", "model", "run", "automatic reason", "first failing oracle check"], rows) if rows else "none", ""]

    (out_dir / "report.md").write_text("\n".join(md), encoding="utf-8")
    for name, table in (("per_run.csv", per_run_csv), ("per_case.csv", case_csv), ("failures.csv", fail_csv)):
        with open(out_dir / name, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows(table)
    print("\n".join(md))
    print(f"\nwrote {out_dir}/ (report.md, per_run.csv, per_case.csv, failures.csv)")


if __name__ == "__main__":
    main()
