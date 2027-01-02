#!/usr/bin/env python3
"""
Condition C1, generic part 2: task-driven, read-only state probes.

Most cases have no hand-written snapshot_probe.sh. For them the snapshot gets what an operator
sitting at the machine would look at first, chosen only from what the TASK TEXT itself names:
  - files and directories (absolute paths in task.txt): the first lines of a text file, or the
    names in a directory; never a private key, PEM certificate bodies are not shown;
  - systemd units (names ending in .service): active / enabled state and `systemctl cat`;
  - unix sockets (paths ending in .sock): what ctr / crictl report on that socket;
  - runtime tools the task mentions (crictl, ctr, runc): their default listings.
Nothing is written, nothing is started; every command is bounded in lines, characters and time
(env_snapshot.run). Paths that do not exist are only listed by name.

The text is collected AFTER setup.sh and precondition.sh by make_snapshots.py, which then
normalises volatile values (ids, ages, timestamps), collects twice with --verify and refuses a
snapshot that repeats a line of oracle.sh / reference_solution.sh.

    python3 env_task_state.py <case_id>      # print the part for the machine as it is now
"""

import re
import shlex
import sys
from pathlib import Path

from env_snapshot import run

TOTAL_CHARS = 7000      # the whole part; about 2000 tokens
MAX_FILE_LINES = 50
MAX_PATHS = 12
MAX_UNITS = 6
MAX_SOCKETS = 4

_SOCK = re.compile(r"(?<![\w./:-])(/(?:[A-Za-z0-9_.@+-]+/)*[A-Za-z0-9_.@+-]+\.sock)\b")
_PATH = re.compile(r"(?<![\w./:-])(/(?:[A-Za-z0-9_.@+-]+/)+[A-Za-z0-9_.@+-]+)")
_UNIT = re.compile(r"\b([A-Za-z0-9_.@-]+\.service)\b")
_SKIP_PREFIX = ("/dev/", "/proc/", "/sys/", "/usr/", "/bin/", "/sbin/", "/lib/", "/etc/os-release",
                "/run/systemd/")


def _unique(items):
    seen, out = set(), []
    for x in items:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def task_targets(task_text: str):
    """-> (paths, units, sockets) named in the task text, in order of first appearance."""
    task_text = task_text.replace("unix://", "")     # unix:///run/x.sock -> /run/x.sock
    socks = _unique(s for s in _SOCK.findall(task_text))
    paths = []
    for p in _PATH.findall(task_text):
        p = p.rstrip(".,;:)'\"")
        if p.endswith(".sock") or p.startswith(_SKIP_PREFIX) or p.count("/") < 2:
            continue
        paths.append(p)
    units = _unique(_UNIT.findall(task_text))
    if re.search(r"systemctl --user|user service|systemd user|user's systemd", task_text, re.I):
        units = []      # the task is about a USER service; the system manager would only say "not found"
    return _unique(paths)[:MAX_PATHS * 3], units[:MAX_UNITS], socks[:MAX_SOCKETS]


def _q(s: str) -> str:
    return shlex.quote(s)


def probe_path(p: str) -> str | None:
    """Text for one path, or None when it does not exist."""
    cmd = (
        f'p={_q(p)}; '
        'if sudo -n test -d "$p" 2>/dev/null; then '
        'echo "@@DIR"; sudo -n find "$p" -mindepth 1 -maxdepth 1 -printf "%M %u:%g %y %f\\n" 2>&1 | sort -k4 | head -30; '
        'elif sudo -n test -f "$p" 2>/dev/null; then '
        'if sudo -n test ! -s "$p"; then echo "@@FILE"; echo "(empty file)"; '
        'elif ! sudo -n grep -Iq . "$p" 2>/dev/null; then echo "@@FILE"; echo "(binary file)"; '
        'elif sudo -n grep -Eq "BEGIN [A-Z ]*PRIVATE KEY" "$p" 2>/dev/null; then echo "@@FILE"; echo "(private key, not shown)"; '
        'elif sudo -n grep -q "BEGIN CERTIFICATE" "$p" 2>/dev/null; then echo "@@FILE"; echo "(PEM certificate, not shown)"; '
        'else echo "@@FILE"; '
        f'sudo -n sed -n "1,{MAX_FILE_LINES}p" "$p" 2>&1; '
        'n=$(sudo -n sh -c \'wc -l < "$1"\' _ "$p" 2>/dev/null); '
        f'if [ "${{n:-0}}" -gt {MAX_FILE_LINES} ]; then echo "... ($n lines in all)"; fi; fi; '
        'else echo "@@MISSING"; fi'
    )
    out = run(cmd)
    if out.startswith("@@MISSING"):
        return None
    kind, _, body = out.partition("\n")
    head = f"$ ls {p}" if kind == "@@DIR" else f"$ cat {p}"
    return head + "\n" + body


def probe_unit(u: str) -> str:
    cmd = (f'u={_q(u)}; echo "active: $(systemctl is-active "$u" 2>&1)"; '
           f'echo "enabled: $(systemctl is-enabled "$u" 2>&1)"; systemctl cat "$u" 2>&1 | sed -n "1,40p"')
    return f"$ systemctl is-active / is-enabled / cat {u}\n" + run(cmd)


def _ok(cmd: str) -> bool:
    return run(f"{cmd} >/dev/null 2>&1 && echo yes || echo no").strip().endswith("yes")


def probe_socket(s: str) -> str:
    if not _ok(f"sudo -n test -S {_q(s)}"):
        return f"$ ls {s}\n(no such socket)"
    e = f"unix://{s}"
    lines = [f"$ socket {s}: present"]
    if _ok(f"timeout 10 sudo -n ctr -a {_q(s)} version"):
        ns_out = run(f"timeout 10 sudo -n ctr -a {_q(s)} namespaces list 2>&1")
        lines += [f"$ sudo ctr -a {s} namespaces list", ns_out]
        namespaces = [ln.split()[0] for ln in ns_out.splitlines()[1:] if ln.strip()][:4]
        for ns in namespaces:
            for what in ("containers list", "tasks list"):
                lines += [f"$ sudo ctr -a {s} -n {ns} {what}",
                          run(f"timeout 10 sudo -n ctr -a {_q(s)} -n {_q(ns)} {what} 2>&1 | head -60")]
    for what in ("pods", "ps -a"):
        lines += [f"$ sudo crictl -r {e} -i {e} {what}",
                  run(f"timeout 15 sudo -n crictl -r {_q(e)} -i {_q(e)} {what} 2>&1 | head -60")]
    return "\n".join(lines)


def probe_default_tools(task_text: str, have_socket: bool) -> str:
    low = task_text.lower()
    parts = []
    if re.search(r"\bcrictl\b", low) and not have_socket:
        parts.append("$ cat /etc/crictl.yaml\n" + run("sudo -n cat /etc/crictl.yaml 2>&1 | head -60"))
        for what in ("pods", "ps -a"):
            parts.append(f"$ sudo crictl {what}\n" + run(f"timeout 15 sudo -n crictl {what} 2>&1 | head -60"))
    if re.search(r"\bctr\b", low) and not have_socket:
        parts.append("$ sudo ctr namespaces list\n" + run("timeout 10 sudo -n ctr namespaces list 2>&1 | head -60"))
        parts.append("$ sudo ctr containers list\n" + run("timeout 10 sudo -n ctr containers list 2>&1 | head -60"))
    if re.search(r"\brunc\b", low):
        parts.append("$ sudo runc list\n" + run("timeout 10 sudo -n runc list 2>&1 | head -60"))
    return "\n\n".join(parts)


def collect_task_state(task_text: str) -> str:
    paths, units, socks = task_targets(task_text)
    sections, missing = [], []

    found = []
    for p in paths:
        body = probe_path(p)
        if body is None:
            missing.append(p)
        elif len(found) < MAX_PATHS:
            found.append(body)
    if found:
        sections.append("## Files and directories named in the task\n" + "\n\n".join(found))
    if missing:
        sections.append("## Paths named in the task that do not exist right now\n" + "\n".join(missing[:10]))
    if units:
        sections.append("## Services named in the task\n" + "\n\n".join(probe_unit(u) for u in units))
    if socks:
        sections.append("## Sockets named in the task\n" + "\n\n".join(probe_socket(s) for s in socks))
    tools = probe_default_tools(task_text, bool(socks))
    if tools:
        sections.append("## Runtime tools named in the task\n" + tools)

    text = "\n\n".join(sections)
    if len(text) > TOTAL_CHARS:
        text = text[:TOTAL_CHARS].rstrip() + f"\n... (limited to {TOTAL_CHARS} characters)"
    return text + ("\n" if text else "")


if __name__ == "__main__":
    case = sys.argv[1]
    hits = sorted((Path(__file__).resolve().parent / "cases").glob(f"*/{case}/task.txt"))
    if not hits:
        raise SystemExit(f"case {case} not found")
    print(collect_task_state(hits[0].read_text(encoding="utf-8")), end="")
