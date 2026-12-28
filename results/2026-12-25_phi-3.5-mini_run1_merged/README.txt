Phi-3.5-mini-instruct C0 run1, merged result (205 rows).
Base: results/2026-12-25_05-07-03/results.csv (raw run). Replaced row comes from results/2026-12-27_18-16-39/results.csv.
Reason: 1 sample had no verdict (setup_ok=False): setup.sh of q73394153 failed in its step 'checking this host has no k3s or kubelet of its own'.
At the end of the run the host held /var/lib/kubelet, /var/log/pods/default_b58642878-seed_*, /var/lib/bench58642878 and a k3s containerd-shim process (see logs/phi-3.5-mini_run1_host_state_after.txt).
The same sample code was re-executed unchanged on a clean host (snapshot ready-8, after git pull).
Replaced rows (position in run, case_id): #200 q73394153
All other 204 rows are the original rows, unchanged.
Result of the re-executed row: oracle_passed=False
