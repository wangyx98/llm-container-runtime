#!/bin/bash
# usage: monitor_run.sh <harness_log> <total_rows>
# prints one status line every 120 s: HH:MM:SS done=N/TOTAL containerd=<state> NRestarts=<n>  (+ " !!!" when not healthy)
# stops after the harness log says "wrote N rows" (one last line is printed first)
LOG="$1"; TOTAL="$2"
[ -n "$LOG" ] && [ -n "$TOTAL" ] || { echo "usage: $0 <harness_log> <total_rows>"; exit 2; }
while true; do
  DONE=$(grep -cE '^\[q[0-9]+\] model=' "$LOG" 2>/dev/null || true)
  ST=$(systemctl is-active containerd 2>/dev/null || true)
  NR=$(systemctl show containerd -p NRestarts --value 2>/dev/null || true)
  FLAG=""; { [ "$ST" = active ] && [ "$NR" = 0 ]; } || FLAG=" !!!"
  echo "$(date +%H:%M:%S) done=${DONE:-0}/$TOTAL containerd=${ST:-?} NRestarts=${NR:-?}$FLAG"
  grep -qE '^wrote [0-9]+ rows' "$LOG" 2>/dev/null && break
  sleep 120
done
echo "$(date +%H:%M:%S) harness finished"
sleep 86400
