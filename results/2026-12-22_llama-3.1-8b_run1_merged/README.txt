Llama-3.1-8B-Instruct C0 run1, merged result (205 rows).
Base: results/2026-12-22_22-42-08/results.csv (raw run). Replaced rows come from results/2026-12-22_23-56-17/results.csv.
Reason: 5 samples had no verdict (setup_ok=False, 'go: downloading go1.34.0 ... toolchain not available')
because sample #30 (q71499683) wrote a go.mod into the harness working directory.
The same sample code was re-executed unchanged on a clean host (snapshot ready-7).
Replaced rows (position in run, case_id): #103 q63515845, #139 q76119356, #141 q78432931, #203 q78631941, #204 q78821163
All other 200 rows are the original rows, unchanged.
