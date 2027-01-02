#!/usr/bin/env python3
"""
Read-only environment snapshot for condition C1.

The snapshot answers "what is true of THIS machine right now?" -- facts a
documentation-only expert could not know (who the commands run as, which runtime
versions are installed, what state the runtime is in) -- and nothing else. It never
changes anything, and it must never contain what the oracle checks for.

Two parts:
  1. collect_generic()   the same few probes for every case (identity, host, tool versions)
  2. <case dir>/snapshot_probe.sh   optional per-case probe (runtime state of that case)

make_snapshots.py drives both after the case's setup.sh/precondition.sh and writes
snapshots/C1/<case_id>.txt. This module is also usable on its own:

    python3 env_snapshot.py            # print the generic part for the current machine
"""

import re
import subprocess
from pathlib import Path

MAX_LINES = 60
MAX_CHARS = 4000
CMD_TIMEOUT = 15


def run(cmd: str) -> str:
    """Run one read-only shell command; stdout+stderr merged, bounded, never raises."""
    try:
        proc = subprocess.run(["bash", "-c", cmd], stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=CMD_TIMEOUT)
        out = (proc.stdout + proc.stderr).rstrip()
        if proc.returncode != 0 and not out:
            out = f"(exit status {proc.returncode})"
    except subprocess.TimeoutExpired:
        out = f"(timed out after {CMD_TIMEOUT}s)"
    lines = out.splitlines()
    if len(lines) > MAX_LINES:
        lines = lines[:MAX_LINES] + [f"... ({len(out.splitlines()) - MAX_LINES} more lines)"]
    return "\n".join(lines)[:MAX_CHARS]


def tool_version(name: str, flag: str = "--version") -> str:
    return (f"if command -v {name} >/dev/null 2>&1; then {name} {flag} 2>&1 | head -3; "
            f"else echo '{name}: not installed'; fi")


# (title, [(shown command, real command), ...]) -- the shown command is what the snapshot prints
GENERIC_SECTIONS = [
    ("Who the commands run as", [
        ("id", "id"),
        ("sudo -n true", "if sudo -n true >/dev/null 2>&1; then echo 'passwordless sudo: yes'; "
                         "else echo 'passwordless sudo: no'; fi"),
    ]),
    ("Host", [
        ("uname -srm", "uname -srm"),
        ("grep PRETTY_NAME /etc/os-release", "grep PRETTY_NAME /etc/os-release"),
        ("stat -fc %T /sys/fs/cgroup", "stat -fc %T /sys/fs/cgroup 2>&1"),
    ]),
    ("Installed runtime tools", [
        (f"{name} --version", tool_version(name)) for name in ("runc", "containerd", "ctr", "crictl", "nerdctl")
    ]),
]


def collect_generic() -> str:
    parts = []
    for title, commands in GENERIC_SECTIONS:
        parts.append(f"## {title}")
        for shown, cmd in commands:
            parts.append(f"$ {shown}")
            parts.append(run(cmd))
        parts.append("")
    return "\n".join(parts).rstrip() + "\n"


# --- volatile values: the same machine state must give the same snapshot text ---------

_TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?")
_JSON_PID = re.compile(r'("pid"\s*:\s*)[1-9]\d*')
_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_HEX64 = re.compile(r"\b[0-9a-f]{64}\b")
_HEX13 = re.compile(r"\b[0-9a-f]{13}\b")          # short ids of crictl
_HEXLONG = re.compile(r"\b[0-9a-f]{16,}\b")       # nonces and hashes that a setup makes at random
_AGO = re.compile(r"\b(?:\d+|About an?|Less than an?)\s+(?:second|minute|hour|day|week|month)s?\s+ago\b", re.I)


def normalize(text: str) -> str:
    text = _ANSI.sub("", text)
    text = _TIMESTAMP.sub("<timestamp>", text)
    text = _JSON_PID.sub(r"\1<pid>", text)
    text = _HEX64.sub("<id64>", text)
    text = _HEX13.sub("<id>", text)
    text = _HEXLONG.sub("<hex>", text)
    text = _AGO.sub("<age> ago", text)
    return "\n".join(line.rstrip() for line in text.splitlines()).strip() + "\n"


# --- oracle leakage guard --------------------------------------------------------------

def leak_check(snapshot: str, case_dir: Path, min_len: int = 15) -> list[str]:
    """Lines of reference_solution.sh / oracle.sh (code lines only) that appear verbatim in
    the snapshot. An empty list is necessary, not sufficient: still read the snapshot."""
    snap_lines = {ln.strip() for ln in snapshot.splitlines()}
    offenders = []
    for name in ("reference_solution.sh", "oracle.sh"):
        path = case_dir / name
        if not path.exists():
            continue
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if len(line) < min_len or line.startswith("#") or line.startswith("echo "):
                continue
            if line in snap_lines or any(line in s for s in snap_lines):
                offenders.append(f"{name}: {line}")
    return offenders


if __name__ == "__main__":
    print(normalize(collect_generic()), end="")
