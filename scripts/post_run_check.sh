#!/bin/bash
# Read-only checks after a benchmark run (nothing is changed on the host).
# usage: bash scripts/post_run_check.sh <label> <harness_log> <results_dir> <expected_rows> <tmux_session> <samples_json>
L="${1:?label}"; H="${2:?harness log}"; D="${3:?results dir}"; N="${4:?expected rows}"; M="${5:?tmux session}"; SMP="${6:?samples json}"
D="${D%/}"; START="$(cat /tmp/run_start.txt 2>/dev/null)"
date -d "$START" >/dev/null 2>&1 || { echo "bad or missing /tmp/run_start.txt: '$START'"; exit 2; }
[ -f "$D/results.csv" ] || { echo "no $D/results.csv"; exit 2; }
[ -f "$H" ] || { echo "no $H"; exit 2; }
sudo -n true 2>/dev/null || { echo "sudo needs a password here; stop (nothing was changed)"; exit 2; }
OUT="logs/${L}_post_run_checks.txt"; MON="logs/${L}_containerd_monitor.txt"
if [ "$M" = none ]; then echo "no monitor for this run" > "$MON"; else tmux capture-pane -p -S - -t "$M:0" > "$MON" 2>/dev/null || { echo "cannot read tmux session $M"; exit 2; }; fi
TMP="$(mktemp)"
sudo journalctl -u containerd --since "$START" --no-pager 2>/dev/null | grep -E "Stopping|Started|Failed|Main process exited|timed out" | cut -c1-150 > "$TMP"
MP="$(systemctl show containerd -p MainPID --value)"
{
echo "### run window: start=$START  checked=$(date '+%F %T')"
echo "S| window: start=$START  checked=$(date '+%F %T')"
echo "### 1 harness log"
echo "S| harness log: lines=$(wc -l < "$H") result_lines=$(grep -c -E '\[q[0-9]+\] model=' "$H") expected=$N"
grep -v -E '\[q[0-9]+\] model=' "$H" | cut -c1-160
echo "### 2 containerd monitor"
echo "S| monitor: status_lines=$(grep -c -E '^[0-9:]{8} done=' "$MON") not_healthy=$(grep -E '^[0-9:]{8} done=' "$MON" | grep -vc 'containerd=active NRestarts=0') last: $(grep -E '^[0-9:]{8} done=' "$MON" | tail -n 1)"
echo "### 3 results"
python3 -I - "$D" "$SMP" <<'PY'
import csv, json, sys, collections
d, smp = sys.argv[1], sys.argv[2]
tf = lambda v: str(v).strip().lower() == "true"
rows = list(csv.DictReader(open(d + "/results.csv", newline="", encoding="utf-8")))
order = [x["case_id"] for x in json.load(open(smp))]
pos = {c: i for i, c in enumerate(order, 1)}
def verdict(r):
    if not (tf(r["setup_ok"]) and tf(r["precondition_passed"])): return "NOVERDICT"
    return "PASS" if tf(r["oracle_passed"]) else "FAIL"
v = collections.Counter(verdict(r) for r in rows)
ids = [r["case_id"] for r in rows]
print("S| results:", len(rows), "rows, in the order of the samples file:", ids == [c for c in order if c in set(ids)], dict(v))
print("S| passes:", [(pos.get(r["case_id"]), r["case_id"]) for r in rows if verdict(r) == "PASS"])
bad = [r for r in rows if verdict(r) == "NOVERDICT"]
print("S| no-verdict rows:", len(bad))
for r in bad: print("S|   ", pos.get(r["case_id"]), r["case_id"], (r["error_message"] or "")[:170].replace("\n", " "))
dx = [r for r in rows if (r["error_message"] or "").startswith("driver exception")]
print("S| driver exceptions:", len(dx), [(pos.get(r["case_id"]), r["case_id"]) for r in dx])
PY
echo "### 4 containerd service"
systemctl show containerd -p MainPID -p NRestarts -p ActiveState -p ActiveEnterTimestamp
echo "S| containerd: NRestarts=$(systemctl show containerd -p NRestarts --value) restarts(Stopping)=$(grep -c Stopping "$TMP") failures=$(grep -c -E 'Failed|Main process exited|timed out' "$TMP")"
grep -E 'Failed|Main process exited|timed out' "$TMP" | sed 's/^/S| /'
echo "restart times:"; grep Stopping "$TMP" | cut -c1-20 | tr '\n' ' '; echo
XD="$(ps -eo pid,ppid,etimes,args | grep -E '[c]ontainerd( |$)' | grep -v shim | awk -v mp="$MP" '$1 != mp' | cut -c1-200)"
echo "S| extra containerd daemons (not the service, main pid $MP): $(printf '%s' "$XD" | grep -c .)"
printf '%s\n' "$XD" | grep . | sed 's/^/S|   /'
echo "### 5 leftovers"
LP="$(ps -eo pid,ppid,etimes,args | grep -E 'bench[0-9]{8}|[b]uildkitd|[d]ockerd|[c]ontainerd-shim|[r]egistry' | grep -v -E 'post_run_check|grep ' | cut -c1-210)"
LS="$(sudo ss -ltnp 2>/dev/null | grep -E ':(80|443|5000)[[:space:]]' | cut -c1-160)"
LD="$(ls -d /var/lib/bench* /run/bench* /tmp/bench* 2>/dev/null)"
LM="$(findmnt -rn 2>/dev/null | grep bench | cut -c1-200)"
NS="$(sudo ctr namespaces ls 2>&1 | awk 'NR>1 {print $1}' | tr '\n' ' ')"
echo "S| leftovers: processes=$(printf '%s' "$LP" | grep -c .) listeners=$(printf '%s' "$LS" | grep -c .) bench_dirs=$(printf '%s' "$LD" | grep -c .) bench_mounts=$(printf '%s' "$LM" | grep -c .)"
printf '%s\n' "$LP" | grep . | head -n 8 | sed 's/^/S|   proc /'
printf '%s\n' "$LS" | grep . | sed 's/^/S|   listen /'
echo "S| ctr namespaces: $NS"
echo "all bench dirs:"; printf '%s\n' "$LD"; echo "all bench mounts:"; printf '%s\n' "$LM"
echo "### 6 clock, sudo CLI use, config state"
CK="$(sudo journalctl -u systemd-resolved --since "$START" --no-pager 2>/dev/null | grep -i 'clock change')"
echo "S| clock steps since start: $(printf '%s' "$CK" | grep -c .)"
printf '%s\n' "$CK" | grep . | head -n 5 | sed 's/^/S|   /'
CL="$(sudo journalctl -t sudo --since "$START" --no-pager -o short-iso 2>/dev/null | grep -E 'COMMAND=(/usr/local/bin/|/usr/bin/)?containerd( |$)' | cut -c1-210)"
echo "S| sudo containerd CLI uses: $(printf '%s' "$CL" | grep -c .)"
printf '%s\n' "$CL" | grep . | head -n 5 | sed 's/^/S|   /'
HC="$(sudo sha256sum -c logs/ready-8_baseline_config_hashes.txt 2>&1)"
echo "S| baseline hash check: $(printf '%s\n' "$HC" | grep -c ': OK') OK, $(printf '%s\n' "$HC" | grep -c ': FAILED') FAILED"
printf '%s\n' "$HC" | grep FAILED | sed 's/^/S|   /'
echo "S| containers.conf.d entries: $(ls -A /etc/containers/containers.conf.d/ | wc -l)"
ls -la /etc/containers/containers.conf.d/
PI="$(sudo timeout -k 2 20 podman info 2>&1 | head -n 2)"
echo "S| podman info: $(printf '%s' "$PI" | grep -c 'reading system config') config errors"
printf '%s\n' "$PI"
BS="$(sudo find /etc /usr/local -xdev -xtype l 2>/dev/null | sort)"
echo "S| broken symlinks: $(printf '%s' "$BS" | grep -c .)"
printf '%s\n' "$BS" | grep . | head -n 6 | sed 's/^/S|   /'
echo "### 7 host invariants (baseline of the snapshot ready-8: host name bench, no docker socket, intact containerd store; ip_forward and netns are information only)"
DIRTY=""
INFO=""
HN="$(hostnamectl --static 2>/dev/null)"; [ "$HN" = bench ] || DIRTY="$DIRTY hostname"
IPF="$(sysctl -n net.ipv4.ip_forward 2>/dev/null)"; [ "$IPF" = 0 ] || INFO="$INFO ip_forward"
NN="$(ip netns list 2>/dev/null | grep -c .)"; [ "$NN" = 0 ] || INFO="$INFO netns"
CR=/var/lib/containerd
ST=ok; { [ -d "$CR/io.containerd.content.v1.content" ] && [ -d "$CR/io.containerd.snapshotter.v1.overlayfs" ]; } 2>/dev/null || { sudo test -d "$CR/io.containerd.content.v1.content" && sudo test -d "$CR/io.containerd.snapshotter.v1.overlayfs"; } 2>/dev/null || ST=MISSING
[ "$ST" = ok ] || DIRTY="$DIRTY containerd_store"
BL="$(sudo find "$CR/io.containerd.content.v1.content/blobs" -type f 2>/dev/null | wc -l)"
DS=no; [ -e /run/docker.sock ] && DS=yes; [ "$DS" = no ] || DIRTY="$DIRTY docker_sock"
TC=no; [ -e "$HOME/.testcontainers.properties" ] && TC=yes; [ "$TC" = no ] || DIRTY="$DIRTY testcontainers_file"
RC="$(git status --short 2>/dev/null | grep -v -E '^\?\? (logs|results)/' | wc -l)"; [ "$RC" = 0 ] || DIRTY="$DIRTY repo_worktree"
NT="$(sudo iptables -t nat -S 2>/dev/null | grep -c -- '^-A')"
echo "S| host invariants: hostname=$HN ip_forward=$IPF netns=$NN containerd_store=$ST blobs=$BL docker.sock=$DS testcontainers_file=$TC repo_worktree_changes=$RC nat_rules=$NT"
if [ -z "$DIRTY" ]; then echo "S| host invariants: CLEAN"; else echo "S| host invariants: DIRTY ($DIRTY )"; fi
[ -z "$INFO" ] || echo "S| host invariants (information only, side effects of dockerd/CNI, not a pollution criterion):$INFO"
ip netns list 2>/dev/null | sed 's/^/S|   netns /'
git status --short 2>/dev/null | grep -v -E '^\?\? (logs|results)/' | head -n 8 | sed 's/^/S|   repo /'
sudo iptables -t nat -S 2>/dev/null | grep -- '^-A' | head -n 5 | sed 's/^/S|   nat /'
HF="$(find "$HOME" -maxdepth 2 -newermt "$START" -type f -not -path "$HOME/c0-baseline/*" -not -path "$HOME/.cache/*" -not -name .bash_history -not -name .viminfo -not -name .lesshst 2>/dev/null | head -n 8)"
echo "S| files in the home directory newer than the run start: $(printf '%s' "$HF" | grep -c .)"
printf '%s\n' "$HF" | grep . | sed 's/^/S|   home /'
} > "$OUT" 2>&1
bash scripts/persist_check.sh "$START" > "logs/${L}_persistent_changes.txt" 2>&1
rm -f "$TMP"
echo "full report: $OUT ($(wc -l < "$OUT") lines), monitor: $MON, persistent changes: logs/${L}_persistent_changes.txt"
grep '^S| ' "$OUT" | cut -c1-230
