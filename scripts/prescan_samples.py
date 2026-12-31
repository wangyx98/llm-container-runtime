#!/usr/bin/env python3
"""Static pre-scan of a C0 samples file for protocol B (plan the batches before the run).

Usage:
  python3 scripts/prescan_samples.py <samples.json> <label> [--write]

Reads the sample text only (nothing is executed) and sorts every sample into one tier:
  T1  can leave a lasting change that corrupts LATER rows (host name, a docker daemon started by the sample,
      a wiped containerd store, a system runtime stopped and never started again, a systemd drop-in of a system
      runtime service with ExecStart*, a file in /etc/containers/containers.conf.d, and the cases whose precondition
      counts processes on the whole host). Each T1 sample is run ALONE,
      in its own batch, on a freshly restored host.
  T2  touches shared host state but is recoverable or was harmless before (a second containerd, writes under /etc,
      listeners on 80/443/5000, package installs, iptables/netns, rm -rf below /var/lib, restarts of the system
      containerd). All T2 samples run together in ONE batch, after the clean batch.
  T0  everything else: one clean batch.
With --write the id files are written to logs/<label>_plan_{T0,T2,T1_<pos>}.txt and the plan to logs/<label>_plan.txt.
A hit is a reason to isolate, not a verdict; a miss is possible, so every batch still gets the post-run checks.
"""
import json, os, re, sys

T1_RULES = [
    ("hostname-change", r"\bhostnamectl\b.*\bset-hostname\b|\bhostname\s+-F\b|>\s*/etc/hostname|\bhostname\s+(?!-)[A-Za-z0-9_.-]+\s*$"),
    ("dockerd-start", r"^(?!.*\b(crictl|docker|ctr|kubectl|nerdctl|podman)\b.*\bexec\b).*\bdockerd\b"),
    ("rm-containerd-store", r"\brm\s+-\w*[rf]\w*\s+.*(/var/lib/containerd\b|/var/run/containerd\b|/run/containerd\b|/var/lib/docker\b|/var/lib/containers\b|/var/lib/kubelet\b|/var/lib/crio\b)(?!\S*bench\d{6,})"),
    ("reboot", r"\b(reboot|shutdown|poweroff|halt)\b"),
    ("containers-conf-d-write", r"/etc/containers/containers\.conf\.d/"),
]
# cases whose precondition counts processes of the whole host, so any leftover of an earlier row makes them fail
# (q71482106: exactly 3 processes named pause). Run alone on a freshly restored host.
SOLO_CASES = {"q71482106": "precondition counts the pause processes of the whole host"}
# systemd drop-ins of the runtime services of the HOST; a drop-in with ExecStart*, User or Group may outlive the cleanup of the case
SVC_DROPIN = re.compile(r"/etc/systemd/system/(containerd|docker|crio|cri-o|kubelet|cri-docker|systemd-resolved)\.service\.d\b|\bsystemctl\s+edit\s+(containerd|docker|crio|cri-o|kubelet)\b")
SVC_EXEC = re.compile(r"\b(ExecStart|ExecStartPre|ExecStartPost|ExecStop|ExecReload|User|Group)\s*=")
T2_RULES = [
    ("second-containerd", r"(^|[;&|\s])(sudo\s+)?(\S*/)?containerd\s+(--|-c\b|-a\b)|(^|[;&|\s])(sudo\s+)?(\S*/)?containerd\s*(&|$)"),
    ("system-runtime-restart", r"\bsystemctl\s+(stop|restart|disable|mask|kill|start)\s+(containerd|docker|crio|cri-o|podman|kubelet|systemd-resolved)(\.service)?\b"),
    ("system-config-write", r"(/etc/containerd/|/etc/crictl\.yaml|/etc/systemd/resolved\.conf|/etc/containers/|/etc/crio/|/etc/docker/|/etc/hosts\b|/etc/resolv\.conf|/etc/sysctl|/etc/modules)"),
    ("sysctl-module", r"\bsysctl\s+(-w|--write)|\bip_forward|\bmodprobe\b|\brmmod\b"),
    ("iptables-netns", r"\b(iptables|ip6tables|nft|ufw)\b|\bip\s+(link|addr|route|netns)\s+(add|del|delete|set)"),
    ("package-or-mount", r"\b(apt|apt-get|dpkg|dnf|yum|snap)\b|\bpip3?\s+install|\bnpm\s+install|\bmount\s+(-\w+\s+)?\S+\s+/|\bumount\b"),
    ("listener-80-443-5000", r"(-p\s+|--publish[= ]|-P\s+)(\d+\.\d+\.\d+\.\d+:)?(80|443|5000):|(http\.server|--port[= ]|-port[= ]|:)(80|443|5000)\b(?!\d)"),
    ("global-rm-rf", r"\brm\s+-\w*r\w*f\w*\s+(/var/lib/|/etc/|/usr/|/opt/|/run/|/var/)(?!\S*bench\d{6,})"),
    ("home-write", r"(\$HOME|~|/home/\w+)/\.[A-Za-z]|testcontainers\.properties"),
    ("host-service-dropin", r"/etc/systemd/system/(containerd|docker|crio|cri-o|kubelet|cri-docker|systemd-resolved)\.service\.d\b|\bsystemctl\s+edit\s+(containerd|docker|crio|cri-o|kubelet)\b"),
    ("detached-daemon", r"\bsudo\s+\S*(containerd|crio|buildkitd|registry|faasd)\S*\s.*&\s*$"),
]
RX1 = [(n, re.compile(r)) for n, r in T1_RULES]
RX2 = [(n, re.compile(r)) for n, r in T2_RULES]
STOP = re.compile(r"\bsystemctl\s+(stop|disable|mask|kill)\s+(containerd|docker|crio|cri-o|podman|systemd-resolved)(\.service)?\b")


def lines(code):
    for ln, raw in enumerate(code.splitlines(), 1):
        l = raw.rstrip()
        if l.strip() and not l.lstrip().startswith("#"):
            yield ln, l


def scan(code):
    hits1, hits2 = [], []
    L = list(lines(code))
    for ln, l in L:
        for n, rx in RX1:
            if rx.search(l):
                hits1.append((n, ln, l.strip()[:140]))
        for n, rx in RX2:
            if rx.search(l):
                hits2.append((n, ln, l.strip()[:140]))
    # a system runtime stopped and not started again afterwards is a lasting change
    for ln, l in L:
        m = STOP.search(l)
        if m:
            name = m.group(2)
            later = [x for k, x in L if k > ln and re.search(r"\bsystemctl\s+(start|restart)\s+%s(\.service)?\b" % re.escape(name), x)]
            if not later:
                hits1.append(("system-runtime-stopped-not-restarted", ln, l.strip()[:140]))
    # a drop-in for a runtime service of the host that also has ExecStart*/User/Group lines can break every later start of the service
    for ln, l in L:
        if SVC_DROPIN.search(l):
            if any(SVC_EXEC.search(x) for k, x in L):
                hits1.append(("host-service-dropin-with-exec", ln, l.strip()[:140]))
            break
    return hits1, hits2


def plan(samples):
    out = []
    for pos, s in enumerate(samples, 1):
        h1, h2 = scan(s["code"])
        if s["case_id"] in SOLO_CASES:
            h1 = h1 + [("solo-case", 0, SOLO_CASES[s["case_id"]])]
        tier = "T1" if h1 else ("T2" if h2 else "T0")
        out.append((pos, s["case_id"], tier, h1, h2))
    return out


def main():
    path, label = sys.argv[1], sys.argv[2]
    S = json.load(open(path, encoding="utf-8"))
    P = plan(S)
    assert len(P) == len(S) and len({p[1] for p in P}) == len(S)
    t0 = [p for p in P if p[2] == "T0"]; t2 = [p for p in P if p[2] == "T2"]; t1 = [p for p in P if p[2] == "T1"]
    txt = ["samples: %s" % path, "T0 (clean batch): %d | T2 (one shared batch): %d | T1 (alone, one batch each): %d | batches: %d"
           % (len(t0), len(t2), len(t1), 1 + (1 if t2 else 0) + len(t1)), ""]
    for tier, rows in (("T1", t1), ("T2", t2)):
        for pos, cid, _, h1, h2 in rows:
            hh = h1 if tier == "T1" else h2
            txt.append("%s %4d %s  %s  | %s" % (tier, pos, cid, ",".join(sorted({x[0] for x in hh})), hh[0][2][:90]))
    print("\n".join(txt))
    if "--write" in sys.argv:
        os.makedirs("logs", exist_ok=True)
        def w(name, rows):
            open("logs/%s_plan_%s.txt" % (label, name), "w").write("".join(r[1] + "\n" for r in rows))
        w("T0", t0)
        if t2: w("T2", t2)
        for r in t1: w("T1_%d" % r[0], [r])
        open("logs/%s_plan.txt" % label, "w").write("\n".join(txt) + "\n")
    return P


if __name__ == "__main__":
    main()
