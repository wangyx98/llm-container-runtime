Llama-3.1-8B-Instruct, C0, run1: RAW result (205 rows). Not the final result.
Rows without a verdict (setup_ok false): 103 q63515845, 139 q76119356, 141 q78432931, 203 q78631941, 204 q78821163.
Cause: sample #30 (q71499683) wrote go.mod into the repo root (the harness working directory). Every later `go` call from there tried to download a Go toolchain that does not exist (go1.34.0) and failed.
Evidence: logs/llama_run1_go_toolchain_evidence.txt.
These 5 samples are re-executed on a clean host with the same code and merged; see the merged folder of this run when it exists.
