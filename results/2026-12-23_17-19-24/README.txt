Llama-3.1-8B-Instruct C0 run3: raw harness result (205 rows). NOT the final result.
Host state changed during this run: sample #144 (q58642878) bind-mounted a directory of the case's loop disk
(/dev/loop5, ext4) over /var/lib/containerd and chowned it to 1337:1337. The mount was never removed
(see logs/llama_run3_mount_evidence.txt, logs/llama_run3_host_state_evidence.txt, logs/llama_run3_containerd_state_evidence.txt).
Samples at positions 145-205 were executed with the host containerd root replaced.
Position 189 (q60208766) has no verdict (setup_ok=False: the lab's Kubernetes API did not answer).
Plan: re-execute positions 145-205 unchanged on a clean host and replace those rows (see the merged folder).
