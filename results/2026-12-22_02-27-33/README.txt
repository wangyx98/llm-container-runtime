Qwen2.5-Coder-7B-Instruct, C0, run3 (raw, NOT final).
- #35 (q72518766) left a host-side 'sudo dockerd --containerd=...' running; #136 (q75346313) setup failed because of it.
- #200 (q73394153) overwrote /etc/environment with a proxy (127.0.0.1:33942) that stopped existing; #201 and #203 setup failed (proxyconnect refused).
Samples #136 and #201-#205 are to be re-executed on a clean host and merged. Evidence: logs/qwen_run3_*.
