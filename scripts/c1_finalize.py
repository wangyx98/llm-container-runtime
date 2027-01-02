#!/usr/bin/env python3
"""Finish the C1 snapshot set (run in the repo root):
  1. copy the reviewed snapshots given with --adopt from snapshots/C1_review into snapshots/C1
  2. remove traces of OTHER cases (a leftover containerd namespace benchNNNNNNNN of an earlier case)
  3. rewrite snapshots/C1/manifest.tsv from the files
"""
import argparse, hashlib, re, shutil
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--adopt", default="", help="comma-separated case ids to copy from C1_review")
ap.add_argument("--dir", default="snapshots/C1")
args = ap.parse_args()
d = Path(args.dir); rev = d.parent / "C1_review"
for c in filter(None, args.adopt.split(",")):
    assert (rev / f"{c}.txt").exists(), f"{c}: no review copy"
    shutil.copyfile(rev / f"{c}.txt", d / f"{c}.txt")
    print("adopted", c)

BENCH = re.compile(r"\bbench(\d{8})\b")
changed = 0
for f in sorted(d.glob("q*.txt")):
    own = f.stem[1:]
    lines = f.read_text(encoding="utf-8").split("\n")
    out, skipping = [], False
    for ln in lines:
        foreign = {m for m in BENCH.findall(ln) if m != own}
        if skipping and (ln.startswith("$ ") or ln.startswith("## ") or not ln.strip()):
            skipping = False
        if ln.startswith("$ ") and foreign:
            skipping = True
            continue
        if skipping:
            continue
        if foreign and re.fullmatch(r"bench\d{8}", ln.strip()):
            continue
        out.append(ln)
    new = "\n".join(out)
    if new != "\n".join(lines):
        f.write_text(new, encoding="utf-8"); changed += 1
        print("scrubbed", f.name)
    left = {m for m in BENCH.findall(new) if m != own}
    assert not left, f"{f.name}: foreign ids left: {left}"

rows = [(f.stem, hashlib.sha256(f.read_bytes()).hexdigest()[:16], str(f.stat().st_size)) for f in sorted(d.glob("q*.txt"))]
(d / "manifest.tsv").write_text("case_id\tsha256_16\tbytes\n" + "\n".join("\t".join(r) for r in rows) + "\n")
print(f"{len(rows)} snapshots, {changed} scrubbed, manifest rewritten")
