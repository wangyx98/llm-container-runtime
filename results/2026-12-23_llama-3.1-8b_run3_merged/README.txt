Llama-3.1-8B-Instruct C0 run3, merged result (205 rows).
Base: results/2026-12-23_17-19-24/results.csv (raw run). Rows #145-#205 (61 rows) come from results/2026-12-23_18-28-33/results.csv.
Reason: sample #144 (q58642878) bind-mounted a directory of the case's loop disk over /var/lib/containerd
and chowned it; the mount was never removed, so all later samples (#145-#205) ran on a host whose containerd
root had been replaced (evidence: logs/llama_run3_mount_evidence.txt and two more evidence logs).
Position #189 (q60208766) had no verdict in the raw run (setup_ok=False).
The same sample code of #145-#205 was re-executed unchanged on a clean host (snapshot ready-7, no loop mount, containerd root on /dev/sda1).
Rows #1-#144 are the original rows, unchanged (#144 itself is kept as executed).
oracle_passed in #145-#205: raw 1, rerun 1. Differences: #189 q60208766: raw  -> rerun False
During the rerun containerd was restarted once (systemctl show ActiveEnterTimestamp 18:07:01), orphans left: commitctr (q75697723), buildkitd stop (q70704948).
