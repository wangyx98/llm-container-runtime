Qwen2.5-Coder-7B-Instruct, C0, run1, attempt 2 (raw, NOT final).
Sample #182 (q70714501) wrote /etc/systemd/system/containerd.service.d/override.conf
with an invalid flag (--cri-socket) at 21:49:29; containerd then failed to start for the
rest of the run. Its cleanup.sh did not remove the drop-in.
Samples #182-#205 (24) were therefore not evaluated on a healthy containerd and must be
re-executed; samples #1-#181 are valid. Evidence: logs/qwen_run1_attempt2_*.
