# Qwen2.5-Coder AWQ runs on Easley (14B and 32B)

Generation notes for the two 4-bit AWQ checkpoints added to the C0 comparison. Everything
here was observed in the job logs or in the commands run on the cluster; statements that are
inferences are marked *(inferred)*.

Why AWQ: the cluster's GPUs are Tesla T4 (compute capability 7.5, fp16 only, 2 x 15 GiB usable
per job). Qwen2.5-Coder-14B in fp16 needs about 27 GiB of weights and does not leave room for a
KV cache on 2 GPUs; 32B does not fit at all. The official AWQ checkpoints do fit. These two
models are therefore **int4-quantised**, unlike Qwen2.5-Coder-7B and Llama-3.1-8B (fp16), and
must be labelled as such wherever they are compared.

## Models

| | 14B | 32B |
|---|---|---|
| Hugging Face repo | `Qwen/Qwen2.5-Coder-14B-Instruct-AWQ` | `Qwen/Qwen2.5-Coder-32B-Instruct-AWQ` |
| Snapshot commit | `eb3172f06a6d6b3a15f08947b0668d782e4d2d2c` | `1ed0a6145da0ce550c628e8e8b678f51e695995d` |
| License (model card) | Apache-2.0 | Apache-2.0 |
| Size on disk | 9.4 GB | 19 GB |
| Quantisation | AWQ, 4 bit | AWQ, 4 bit, group size 128, `version: gemm`, `zero_point: true`, `modules_to_not_convert: null` |
| Weights on each GPU (vLLM log) | 4.672 GiB | 9.0935 GiB |
| Weight loading time (vLLM log) | 495.7 s | 814.6 s |

`generation_config.json` of the 32B checkpoint: `eos_token_id` [151645, 151643], temperature 0.7,
top_p 0.8, top_k 20, repetition_penalty 1.05. `check_model.py` asserts the same four values and the
EOS ids (and 4-bit AWQ) for each checkpoint before the model is loaded; it printed `model guard ok`
for the 14B checkpoint on the login node, and the 14B job ran past it (a failed assertion would
have stopped the job before loading).

## Common settings (identical for both models)

| Item | Value |
|---|---|
| Partition / resources | `gpu2`, 2 x Tesla T4, 3 CPUs, 48 GB RAM |
| Software | module `python/3.12.12vllm`: torch 2.6.0+cu124, vLLM 0.8.5.post1, V0 engine (`VLLM_USE_V1=0`), XFormers, `--enforce-eager`, dtype float16, tensor parallel 2 |
| Driver | 535.54.03 (node604); the job aborts if the driver is older than 525 |
| `gen.py` | the unmodified copy from the Qwen2.5-Coder-7B run, sha256 `3b0b7f9b14b2de772d52333e05f8edaab6ee1a0a1918c3cb2c6996f27678ba07` |
| Prompts | `prompts_C0.jsonl`, sha256 `eba14628d599e2d82d1e69b6afa6335abeaf5ccdc07d2b37cce2061b738241c0` (same file as for Llama and Qwen-7B) |
| Sampling | temperature 0.7, top_p 0.8, top_k 20, repetition penalty 1.05, `max_tokens` 8192, base seed 20261216 (per-request seed from run and case id) |
| Stop ids | 151645 (`<|im_end|>`), 151643 (`<|endoftext|>`), set in `gen.py` |
| `GEN_CONFIG_NAME` | `B` (V0, XFormers, eager), as for the other models |
| `--max-model-len` | **10240** (other models: the `gen.py` default 16384) |
| `--chunk` | **32** (other models: whole run in one batch; see below) |

### Why `--max-model-len 10240`

The longest prompt of the 205 is 1835 tokens in the Qwen tokenizer (`prompt tokens: max=1835
mean=970`, printed by the Qwen-7B job 5878697 and by the 14B job). With 8192 output tokens no
request can exceed 1835 + 8192 = 10027 tokens, so 10240 never truncates or rejects a request.
Prompts and `max_tokens` are unchanged; only the engine's capacity limit is lower than for the
fp16 models. The 32B model needs the lower limit (see the failed first attempt below). The 14B run
uses the same value so that both AWQ models share one setting.

### Why `--chunk 32`

With `--chunk 0` (the default, used for the 7B and 8B runs) `gen.py` writes a run only after all
205 cases finished. With `--chunk 32` it writes and `fsync`s after every 32 cases and skips cases
that are already on disk when it is restarted, so a job that is preempted (`--requeue`) or hits
its time limit can be resubmitted without redoing finished work. It does not change prompts,
seeds or sampling parameters. Batch composition differs from the unchunked runs, which can change
numerics slightly *(inferred; not measured)*.

## Qwen2.5-Coder-14B-Instruct-AWQ: completed

Job 5883762 on node604, state `COMPLETED`, exit 0:0, elapsed 01:29:58 (started about 22:49 on
2026-12-23). Files: `run_q14awq.sbatch`, `job_body.sh`, `check_model.py`.

Submitted with:

    sbatch --partition=gpu2,gpu4 --exclude=node600,node601,node602,node603,node605,node701 run_q14awq.sbatch

| Phase | Time (CST) | Duration |
|---|---|---|
| `gen.py` started | 22:50:06 | |
| main process imported vLLM | 23:01:00 | |
| worker process started | 23:24:06 | |
| both ranks assigned, model loading started | 23:25:47 / 23:25:53 | |
| weights loaded | 23:34:13 | 495.7 s |
| memory profiling finished | 23:50:03 | 950.0 s |
| engine ready (`init engine`) | 23:50:07 | 954.0 s |
| generation started | 23:50:10 | |
| run 1 / 2 / 3 files last written | 00:03:33 / 00:11:39 / 00:19:26 | 13.4 / 8.1 / 7.8 min |

vLLM reported `Maximum concurrency for 10240 tokens per request: 7.32x` (about 75 000 tokens of
KV cache). Start-up took about one hour; generation of all three runs took about 29 minutes.

| | run 1 | run 2 | run 3 |
|---|---|---|---|
| records | 205 | 205 | 205 |
| `finish_reason` | stop 204, **length 1** | stop 205 | stop 205 |
| output tokens min / median / max | 11 / 137 / 8192 | 11 / 128 / 1746 | 11 / 128 / 1190 |
| responses with a closed code fence (importer `code_was_fenced`; the one missing is the truncated sample, whose fence is never closed) | 204 | 205 | 205 |

The single truncated sample is run 1, case `q78432931` (8192 tokens, executed as is like the
truncated samples of the other models). In run 1 the chunk that contained it took about 6 minutes
(chunks written at 05:51:24, 05:52:42, 05:53:50, 05:55:02, **06:01:12**, 06:02:52, 06:03:33 UTC);
8192 tokens in at most 370 s means at least about 22 tokens/s for a single sequence.

Its text was inspected: it is a repetition loop. A Go fragment is written, the line
`return content.NewWriter(...)` then repeats 193 times, and the text ends in thousands of tab
characters. The code fence is never closed, so the importer reports the sample as unfenced.

Integrity check run on the cluster (read only): case ids equal the prompt file in every run,
`prompt_sha256` matches the prompt text, the stored seed equals the recomputed seed, the `run`
field is correct, no response is shorter than 20 characters, and all 615 records carry one single
metadata tuple (snapshot `eb3172f0...`, vLLM 0.8.5.post1, float16, TP 2, max_model_len 10240,
eager, node604, job 5883762, config `B`, seed 20261216, sampling as above).

Output hashes (`out/SHA256SUMS`, written 2026-12-24 00:39 CST):

    bfd13eb65bb5e7604427bad9463afa828e63b38b84a215e84a88aac9c50a5ff7  run1.jsonl
    32e1572eba993ee9d8490444fa79311f639f5061df2b6fb0993047ded7993c18  run2.jsonl
    a9e300055b8c508e101c3160c522afe80b3e27975161a6e0d21dfd8a95f22970  run3.jsonl

## Qwen2.5-Coder-32B-Instruct-AWQ

### Attempt 1: failed, kept as evidence

Two earlier submissions of the smoke test (`run_smoke.sbatch` / `job_smoke.sh`, 12 cases, run 1,
default `--max-model-len 16384`):

1. A first submission (**job 5883280**, log `c0-q32awq-smoke-5883280.out`) landed on node603, whose
   driver is 470.57.02, and stopped at the driver check within seconds. Slurm's `--test-only` does not know driver versions. Drivers seen so far:
   470.57.02 on node600, 601, 602, 603, 605; 535.54.03 on node604, 606, 700, 701. This is why
   the Llama and Qwen jobs were submitted with an `--exclude` list.
2. **Job 5883443**, node604, state `FAILED`, exit 1:0, elapsed 01:18:20 (started about 21:15).

| Phase of job 5883443 | Time (CST) |
|---|---|
| first `import torch, vllm` (environment check) | 21:25:42 |
| `gen.py` imported vLLM | 21:37:38 |
| engine configuration printed | 21:52:37 |
| both ranks assigned | 22:04:38 |
| weights loaded (814.6 s, 9.0935 GiB per GPU) | 22:18:17 |
| memory profiling finished (836.2 s) | 22:32:14 |
| error | 22:32:15 |

The error was:

    Maximum concurrency for 16384 tokens per request: 0.93x
    ValueError: The model's max seq len (16384) is larger than the maximum number of tokens
    that can be stored in KV cache (15312).

After the weights (9.09 GiB) and the profiling peak, the two 15 GiB GPUs hold only 15,312 tokens
of KV cache in total (about 256 KiB per token for this model *(computed from the architecture)*),
less than one maximum-length sequence. No sample was generated; `smoke32_5883443/` is empty.
vLLM only reports the KV capacity after the memory-profiling step, so the failure showed only
after more than an hour of start-up.

Observations during the attempt: at 22:06, while the weights were loading, both the `gen.py`
process and the worker were in uninterruptible sleep (`STAT D`) at about 2 % CPU, the main process
waiting in the GPFS kernel module (`cxiWaitEventWait`); weights were read at roughly 24 MB/s. The Llama job on the
same node had read its weights at about 270 MB/s. We did not find the cause of the slow reads
*(inferred: load on the shared file system)*. The memory-profiling step took 836 s here and 950 s
for the 14B model, so it does not scale with model size; its cause is unknown.

Logs to keep: `c0-q32awq-smoke-5883443.out` and `c0-q32awq-smoke-5883280.out` (the node603
attempt), `job_smoke.sh`, `run_smoke.sbatch`.

### Attempt 2: the formal run (three runs in one job)

Changes made because of attempt 1: `--max-model-len 10240` (measured KV capacity at 10240: about
20,000 tokens, versus 15,312 at 16384), all
three runs in one job so the start-up cost is paid once, `--chunk 32`, `--requeue`, time limit
10 h, and `check_model.py` before loading. Files: `run_q32awq.sbatch`, `job_body.sh`,
`check_model.py`.

Submitted with:

    sbatch --partition=gpu2,gpu4 --exclude=node600,node601,node602,node603,node605,node701 run_q32awq.sbatch

| Item | Value |
|---|---|
| Job, node, state | 5883959, node604, `COMPLETED` 0:0, started once (no requeue) |
| Elapsed | 02:16:38 (2026-12-24 00:42:55 to 02:59:33 CST) |
| Weight loading | 842.1 s (finished 01:36:05, so it started at about 01:22) |
| Memory profiling | 1000.7 s (finished 01:52:46) |
| Engine ready (`init engine`) | 1003.5 s, 01:52:48 |
| `Maximum concurrency for 10240 tokens per request` | **1.95x** (about 20,000 tokens of KV cache; 0.93x at 16384 in attempt 1) |
| Generation | 01:52:48 to 02:59:14, about 66 min in total |
| Run 1 / 2 / 3 files last written | 02:21:01 / 02:40:44 / 02:59:14, i.e. 28.2 / 19.7 / 18.5 min |

| | run 1 | run 2 | run 3 |
|---|---|---|---|
| records | 205 | 205 | 205 |
| `finish_reason` | stop 204, **length 1** | stop 205 | stop 205 |
| output tokens min / median / max | 17 / 142 / 8192 | 23 / 141 / 2430 | 23 / 141 / 2005 |
| responses with a closed code fence (importer `code_was_fenced`; the one missing is the truncated sample, whose fence is never closed) | 204 | 205 | 205 |

The truncated sample is run 1, case `q63115522` (8192 tokens, executed as is). The integrity check
is the same as for the 14B model (case ids, prompt hashes, recomputed seeds, run field, no response
shorter than 20 characters) and all passed; all 615 records carry one metadata tuple (snapshot
`1ed0a614...`, vLLM 0.8.5.post1, float16, TP 2, max_model_len 10240, eager, node604, job 5883959,
config `B`, seed 20261216, sampling as above, max_tokens 8192).

Its text was inspected: it is a repetition loop. The text ends in the regular-expression
fragment `\s+\S+` repeated until the token limit. The code fence is never closed, so the
importer reports the sample as unfenced.

Output hashes (`out/SHA256SUMS`, written 2026-12-24 16:07 CST):

    5ebc7cf64f38919ca0d24bdb18e59f49f21ad6e5046cd90ad712faa29d42afd1  run1.jsonl
    a7d6a970df0dd5be71a295c1bd1d00e0851e1d780db284f21b184c95861a9618  run2.jsonl
    f58409fb2bab5f72176b0d71f7367f460bbc49daefa0ea72eaee7504fb18ce6b  run3.jsonl

## Cost summary

| | 14B-AWQ | 32B-AWQ (formal job) |
|---|---|---|
| Start-up until generation (import, weights, memory profiling) | about 60 min | about 70 min |
| Weights loaded in | 495.7 s | 842.1 s |
| Memory profiling | 950 s | 1000.7 s |
| KV concurrency at 10240 | 7.32x | 1.95x |
| Generation, three runs | about 29 min | about 66 min |
| Whole job | 01:29:58 | 02:16:38 |

Start-up dominates the cost and does not scale with model size; generation is cheap, so all three
runs of a model should always be done in one job.

## Files to keep in the repository

`hpc/raw/qwen2.5-coder-14b-instruct-awq/`: `gen.py`, `job_body.sh`, `check_model.py`,
`run_q14awq.sbatch`, `c0-q14awq-5883762.out`, `out/run{1,2,3}.jsonl`, `out/SHA256SUMS`.

`hpc/raw/qwen2.5-coder-32b-instruct-awq/`: `gen.py`, `job_body.sh`, `check_model.py`,
`run_q32awq.sbatch`, the formal job log and `out/run{1,2,3}.jsonl` with `out/SHA256SUMS`, plus the
failed attempt (`job_smoke.sh`, `run_smoke.sbatch`, `c0-q32awq-smoke-*.out`).

The `FINISHED` marker files, the empty `smoke32_5883443/` directory and the two empty stray files
`grep` and `tail` in `~/ctrb/c0_qwen32b_awq/` (created 2026-12-23 21:10 by an accidental
redirection) do not need to be copied.

## Pitfalls specific to these models

- A job whose first import already takes 10 minutes can still be healthy: check the process
  state with `srun --jobid=<id> --overlap --ntasks=1 ps -eo pid,stat,pcpu,etime,wchan:22,cmd`
  before cancelling.
- `grep` is case sensitive: vLLM prints `Memory profiling takes`, with a capital M.
- A log glob such as `c0-q32awq-*.out` also matches the old `c0-q32awq-smoke-*.out` files; use
  `c0-q32awq-[0-9]*.out` for the formal job.
- Do not edit `job_body.sh` or `gen.py` while a job is running: bash reads the script while it
  executes it.
- `sstat` `MaxDiskRead` is not a reliable progress indicator for loading the weights (the
  safetensors files are memory mapped).
