# Open-weight generation on the Easley HPC (Auburn University)

Open-weight models are not run on the benchmark VM. The HPC cluster only **generates text**
(one raw record per case and run); executing and scoring the generated shell code stays in the VM.
Nothing but the C0 prompts goes to the cluster (no repository, no case scripts, no oracles,
no other models' samples, no API keys).

Everything below was observed between 2026-12-19 and 2026-12-21. Cluster configuration changes;
check it before reusing these node lists.

## Model and run

| Item | Value |
|---|---|
| Model | `Qwen/Qwen2.5-Coder-7B-Instruct`, commit `c03e6d358207e414f1eca0bb1891e29f1db0e242` |
| Condition | C0: task text + the passwordless-`sudo` sentence (`hpc/prompts_C0.jsonl`, 205 cases) |
| Runs | 3 independent runs, one fixed seed per (run, case) |
| Prompt format | one user message through the model's chat template (the Qwen2.5 template adds its default system prompt) |
| Sampling | temperature 0.7, top_p 0.8, top_k 20, repetition_penalty 1.05 (model card), `max_tokens` 8192 |
| Seeds | base seed 20261216; per-request seed derived from the SHA-256 of `<base>:<run>:<case_id>` (mod 2^31-1) |
| Stop tokens | 151645 (`<|im_end|>`), 151643 (`<|endoftext|>`) |
| Engine | vLLM 0.8.5.post1 (V0 engine), torch 2.6.0+cu124, transformers 4.57.6, xformers 0.0.29.post2 |
| Precision / parallelism | float16, tensor parallel 2, `max_model_len` 16384, `gpu_memory_utilization` 0.90, **`--enforce-eager`** |

Why these choices:

- fp16 weights need about 15.2 GB, more than one T4 (15 GB), so two GPUs on one node are required.
  Quantizing to fit one GPU would change the model and was not done.
- T4 has compute capability 7.5. vLLM's V1 engine refuses to start below 8.0, so the V0 engine
  (`VLLM_USE_V1=0`, `VLLM_ATTENTION_BACKEND=XFORMERS`) is used; bfloat16 is cast to float16.
- With CUDA graphs on, the first large prefill batch ran out of memory: graph capture took 1.08 GiB
  per GPU outside the 0.90 budget, leaving about 250 MiB free. With `--enforce-eager` the same job
  completed without out-of-memory errors. (The memory reading is our interpretation of the log.)

## Cluster facts that matter

- The login node has internet; **compute nodes do not**. The model is downloaded on the login node
  into a private `HF_HOME`, and jobs run with `HF_HUB_OFFLINE=1`.
- Module `python/3.12.12vllm` provides the stack above (Python 3.12.12, GCC 10.5 loaded with it).
- The NVIDIA driver differs between GPU nodes. Nodes 604, 606, 700, 701: driver 535.54.03 with
  `libcuda.so.1`, usable. Nodes 600-603 and 605: kernel driver 470.57.02 without `libcuda`/`libnvidia-ml`;
  the CUDA 12 stack fails there (`libcuda.so.1: cannot open shared object file`). They are excluded.
- A job needs both GPUs of one node. Slurm start estimates are upper bounds (they assume running jobs
  use their whole time limit); real starts were much earlier.

## Files

| File | Role |
|---|---|
| `hpc/prompts_C0.jsonl` | prompts (`case_id`, `category`, `prompt`), built with the same `build_prompt` as the API path |
| `hpc/raw/<model-dir>/gen.py` | offline vLLM generation; resumable; writes `out/run<k>.jsonl` with the full sampling and environment metadata |
| `hpc/raw/<model-dir>/run_qwen.sbatch`, `job_body.sh` | Slurm wrapper and job body: environment dump, driver / GPU-count checks, 5-case smoke test, then the three runs |
| `hpc/raw/<model-dir>/out/run<k>.jsonl` | unmodified raw output |
| `hpc/raw/<model-dir>/c0-qwen-<jobid>.out` | job log |
| `hpc/import_hpc_samples.py` | raw output -> benchmark sample file (verifies prompt hashes, same `extract_code`) |

The job body checks the driver major version (>= 525), `libcuda.so.1` and that two GPUs are visible
before loading anything, then runs a 5-case smoke test in the first configuration that passes
(here eager mode) and only then the full runs.

## Reproduce

1. On the login node: download the model at the commit above into `$HF_HOME`, upload
   `prompts_C0.jsonl` and check its sha256.
2. Copy `gen.py`, `run_qwen.sbatch` and `job_body.sh` next to it and submit:

        sbatch --partition=gpu2,gpu4 --exclude=node600,node601,node602,node603,node605,node701 run_qwen.sbatch

   (2 GPUs on one node, 8 CPUs, 64 GB, 5 h limit; the job finishes by writing `out/FINISHED`.)
3. Copy `out/run<k>.jsonl` back, compare the sha256 sums, run `hpc/import_hpc_samples.py` per run.

## What this run produced

| Item | Value |
|---|---|
| Job | 5878697 on node606, 42 min 12 s, state COMPLETED |
| `finish_reason` run 1 / 2 / 3 | stop 203 + length 2 / stop 202 + length 3 / stop 204 + length 1 |
| Truncated outputs | repetition loops (the same import lines repeated) until the 8192-token limit; different cases in each run |
| `gen.py` sha256 | `3b0b7f9b14b2de772d52333e05f8edaab6ee1a0a1918c3cb2c6996f27678ba07` |
| `job_body.sh` sha256 | `e0bb317ab4774f3201e34b2f17b854d4ce500d2d0b23747bcf7d727b1ae88b35` |
| `out/run1.jsonl` sha256 | `cc386ffd4dc861ee5386e4631466703707b1a531d2ded31725b96e29898783e9` |
| `out/run2.jsonl` sha256 | `1d3927921dce121cef438a9a16f31e965ff529b44cf3e4cbae14d1aef70f61bc` |
| `out/run3.jsonl` sha256 | `97b16582e5ea1ea7bdf7ec427adfd35dc33cdd9642994f656c06e2e1e40d9f4c` |

## Pitfalls we hit

- A batch job does not necessarily have `nvidia-smi` on its `PATH`; the job body looks it up and extends `PATH`.
- Never run a network command on a compute node without `timeout -k 5 <seconds>`. A hung command in a
  batch job left a process the scheduler could not kill, and the node was put into `drain`
  ("Kill task failed") until an administrator resumed it.
- A node can hand out a GPU that does not initialize: on one node a GPU failed with
  `NVRM: ... RmInitAdapter failed`, Slurm still allocated it, and the job saw one GPU instead of two.
  The job body therefore counts visible GPUs and stops if there are fewer than two.
- Do not resubmit a pending job to "try again": cancelling loses the queue position.
- A node can have free GPUs but no free CPUs (a large CPU job occupies it); the job then stays pending.
