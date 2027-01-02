#!/usr/bin/env python3
"""
Condition C1, step 1: collect ONE environment snapshot per case.

For every case it runs the harness lifecycle only as far as the state the model's commands
will start from -- and no further:

    cleanup.sh -> setup.sh -> precondition.sh -> [snapshot] -> cleanup.sh

(no model solution, no oracle), then writes snapshots/C1/<case_id>.txt. The snapshot is
collected once and reused for every model and every run, so all models see byte-identical
input. generate_llm_samples.py --snapshot-dir snapshots/C1 appends it to the prompt.

Run it where the benchmark runs (the VM with containerd/runc), as the same user that will
later run run_benchmark.py:

    python3 make_snapshots.py --cases q74317699 --print        # look at one snapshot
    python3 make_snapshots.py --cases q74317699 --verify       # twice; must be identical
    python3 make_snapshots.py --cases q74317699,q65650082,...  # the pilot set

Each snapshot = generic part (env_snapshot.py) + cases/<cat>/<case_id>/snapshot_probe.sh
(optional). Volatile values (timestamps, pids) are normalised so reruns give the same text.
A snapshot that contains a line of reference_solution.sh / oracle.sh is refused.
"""

import argparse
import hashlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))

from src.cfg_reader import primary  # noqa: E402
from src.utils.shell import run_script  # noqa: E402

import env_snapshot  # noqa: E402
import env_task_state  # noqa: E402


def find_case_dir(case_id: str) -> Path:
    hits = sorted((REPO_ROOT / "cases").glob(f"*/{case_id}"))
    if not hits:
        raise SystemExit(f"error: case {case_id} not found under {REPO_ROOT / 'cases'}")
    return hits[0]


def collect_once(case_dir: Path, timeout: int) -> tuple[str | None, str | None]:
    """-> (snapshot text, error). Always runs cleanup.sh afterwards."""
    try:
        run_script(case_dir / "cleanup.sh", timeout=timeout)            # same reset as the harness
        setup = run_script(case_dir / "setup.sh", timeout=timeout)
        if not setup.ok:
            return None, f"setup.sh failed: {setup.stderr.strip()[-300:]}"
        pre = run_script(case_dir / "precondition.sh", timeout=timeout)
        if not pre.ok:
            return None, "precondition.sh failed (environment not in the expected initial state)"

        text = "# Environment snapshot (read-only; taken after setup, before your commands run)\n\n"
        text += env_snapshot.collect_generic()
        probe = case_dir / "snapshot_probe.sh"
        if probe.exists():
            res = run_script(probe, timeout=timeout)
            text += "\n" + (res.stdout + res.stderr)
        else:
            task_file = case_dir / "task.txt"
            state = env_task_state.collect_task_state(task_file.read_text(encoding="utf-8")) if task_file.exists() else ""
            print(f"  note: no snapshot_probe.sh for {case_dir.name}: generic part + task-driven state ({len(state)} chars)")
            text += "\n" + state
        return env_snapshot.normalize(text), None
    finally:
        run_script(case_dir / "cleanup.sh", timeout=timeout)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cases", default=None, help="comma-separated case_id(s)")
    ap.add_argument("--cases-file", default=None, help="file with one case_id per line (order kept)")
    ap.add_argument("--skip-existing", action="store_true", help="skip cases that already have a snapshot file")
    ap.add_argument("--out-dir", default=str(REPO_ROOT / "snapshots" / "C1"))
    ap.add_argument("--config", default=str(REPO_ROOT / "conf" / "config.yaml"))
    ap.add_argument("--verify", action="store_true",
                    help="collect twice (two full setup/cleanup cycles) and require identical text")
    ap.add_argument("--print", dest="show", action="store_true", help="print each snapshot")
    ap.add_argument("--allow-leak", action="store_true",
                    help="write the snapshot even if the leak check fires (not for experiments)")
    args = ap.parse_args()

    if bool(args.cases) == bool(args.cases_file):
        ap.error("give exactly one of --cases and --cases-file")
    if args.cases_file:
        case_ids = [l.strip() for l in Path(args.cases_file).read_text().splitlines() if l.strip() and not l.startswith("#")]
    else:
        case_ids = [c.strip() for c in args.cases.split(",") if c.strip()]
    timeout = primary.load(args.config).get("timeout", 120)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    rows, bad = [], []

    for case_id in case_ids:
        if args.skip_existing and (out_dir / f"{case_id}.txt").exists():
            print(f"=== {case_id}: snapshot exists, skipped ===")
            continue
        case_dir = find_case_dir(case_id)
        print(f"=== {case_id} ({case_dir.parent.name}) ===")
        text, err = collect_once(case_dir, timeout)
        if err:
            print(f"  FAILED: {err}")
            bad.append(case_id)
            continue

        if args.verify:
            again, err2 = collect_once(case_dir, timeout)
            if err2 or again != text:
                import difflib
                print("  NOT DETERMINISTIC between two collections -- fix the probe or normalize():")
                if again is not None:
                    dbg = out_dir.parent / "C1_debug"
                    dbg.mkdir(parents=True, exist_ok=True)
                    (dbg / f"{case_id}.run1.txt").write_text(text, encoding="utf-8")
                    (dbg / f"{case_id}.run2.txt").write_text(again, encoding="utf-8")
                    diff = list(difflib.unified_diff(text.splitlines(True), again.splitlines(True),
                                                     "run1", "run2", n=1))
                    sys.stdout.writelines(diff[:50])
                    if len(diff) > 50:
                        print(f"  ... ({len(diff) - 50} more diff lines; both texts are in {dbg})")
                bad.append(case_id)
                continue
            print("  verified: two collections are identical")

        leaks = env_snapshot.leak_check(text, case_dir)
        if leaks and not args.allow_leak:
            print("  REFUSED: snapshot repeats lines of the oracle / reference solution:")
            for line in leaks:
                print(f"    {line}")
            bad.append(case_id)
            continue

        if len(text) > 9000:
            print(f"  WARNING: {len(text)} chars, longer than planned (about 2000-2500 tokens)")
        (out_dir / f"{case_id}.txt").write_text(text, encoding="utf-8")
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
        rows.append((case_id, sha, len(text.encode("utf-8"))))
        print(f"  wrote {out_dir / (case_id + '.txt')}  sha256={sha}  {len(text)} chars")
        if args.show:
            print("  " + "-" * 60)
            print(text)
            print("  " + "-" * 60)

    if rows:
        manifest = out_dir / "manifest.tsv"
        old = {}
        if manifest.exists():
            for line in manifest.read_text().splitlines()[1:]:
                parts = line.split("\t")
                old[parts[0]] = parts
        for cid, sha, n in rows:
            old[cid] = [cid, sha, str(n)]
        manifest.write_text("case_id\tsha256_16\tbytes\n" + "\n".join("\t".join(v) for _, v in sorted(old.items())) + "\n")
        print(f"\nmanifest: {manifest}")
    if bad:
        print(f"\nproblem case(s): {bad}")
        sys.exit(1)


if __name__ == "__main__":
    main()
