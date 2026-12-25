# Qwen2.5-7B-Instruct and Phi-3.5-mini runs on Easley

Generation notes for the two fp16 checkpoints added to the C0 comparison after the AWQ models
(see `docs/hpc_qwen_awq_14b_32b.md`). Everything here was observed in the job logs or in the
commands run on the cluster; statements that are inferences are marked *(inferred)*. 

Purpose of the two models (horizontal line of the comparison):

- **Qwen2.5-7B-Instruct** is the general-purpose sibling of Qwen2.5-Coder-7B-Instruct (same
  architecture, tokenizer and size). The pair shows what code-specific training adds.
- **Phi-3.5-mini-instruct** adds a different family at a smaller size (about 3.8B) and is one of
  the models of the ITAB comparison table.

Both are stored as bf16 and are run in **fp16** on the Tesla T4 GPUs (compute capability 7.5, no
bf16). vLLM logged `Casting torch.bfloat16 to torch.float16` for the Phi job. Unlike the AWQ
models, neither is quantised.

## Models

| | Qwen2.5-7B-Instruct | Phi-3.5-mini-instruct |
|---|---|---|
| Hugging Face repo | `Qwen/Qwen2.5-7B-Instruct` | `microsoft/Phi-3.5-mini-instruct` |
| Snapshot commit | `a09a35458c702b33eeacc393d103063234e8bc28` | `2fe192450127e6a83f7441aef6e3ca586c338b77` |
| License (model card) | Apache-2.0 | MIT |
| Size on disk (`du -sh` of the cache directory) | 15 GB | 7.2 GB |
| Stored dtype / run dtype | bfloat16 / float16 | bfloat16 / float16 |
| Context in `config.json` | 32768 | 131072 (longrope, original 4096) |

### Stop tokens and chat templates (read from the snapshots on the login node)

| | Qwen2.5-7B-Instruct | Phi-3.5-mini-instruct |
|---|---|---|
| `generation_config.json` `eos_token_id` | `[151645, 151643]` = `<|im_end|>`, `<|endoftext|>` | `[32007, 32001, 32000]` = `<|end|>`, `<|assistant|>`, `<|endoftext|>` |
| `config.json` `eos_token_id` | 151645 | 32000 |
| Tokenizer `eos_token` | `<|im_end|>` | `<|endoftext|>` |
| `STOP_IDS` in `gen.py` | `[151645, 151643]` | `[32000, 32001, 32007]` |
| Sampling values in `generation_config.json` | temperature 0.7, top_p 0.8, top_k 20, repetition_penalty 1.05 | **none** |
| Chat template output for one user turn "HELLO" | system prompt "You are Qwen, created by Alibaba Cloud. You are a helpful assistant." added automatically, then user turn | `<|user|>\nHELLO<|end|>\n<|assistant|>\n`, no system prompt |

Phi-3.5-mini ends an answer with `<|end|>` (32007), which is **not** its `config.json` EOS (32000).
A generation script that only used the `config.json` value would not stop at the end of the
answer, so 32007 must be in `STOP_IDS`. In the Phi job 609 of the 610 normally finished samples
have `stop_reason` 32007; the other one (run3, case q75716847) stopped on the model's own EOS,
probably 32000 *(inferred; not checked)*.

## Settings

| Item | Qwen2.5-7B-Instruct | Phi-3.5-mini-instruct |
|---|---|---|
| Directory / job name | `~/ctrb/c0_qwen7b_inst`, `c0-q7inst` | `~/ctrb/c0_phi35mini`, `c0-phi35` |
| Slurm job | 5890149 | 5890150 |
| Node | node604 (driver 535.54.03) | node604 (driver 535.54.03) |
| Resources | `gpu2`, 2 x Tesla T4, 3 CPUs, 48 GB RAM, 4 h limit, `--requeue` | same |
| Software | module `python/3.12.12vllm`: torch 2.6.0+cu124, vLLM 0.8.5.post1, V0 engine (`VLLM_USE_V1=0`), XFormers, `--enforce-eager`, float16, tensor parallel 2 | same |
| `gen.py` | unmodified copy from the Qwen2.5-Coder-7B run, sha256 `3b0b7f9b14b2de772d52333e05f8edaab6ee1a0a1918c3cb2c6996f27678ba07` | copy of the Llama-3.1-8B `gen.py` (sha256 `a9e7bf6cc7b9c2b5d8beb9c14b01b3c6f4d857acdb0cbff762832ffd4b4a4eb7`) with the single `STOP_IDS` line replaced; sha256 of the result `c1e9fad8cf72139db1bb7d9780069685757173dcf02e18b1889f2124eef6e9fa` |
| Prompts | `prompts_C0.jsonl`, sha256 `eba14628d599e2d82d1e69b6afa6335abeaf5ccdc07d2b37cce2061b738241c0` (same file as for all earlier models) | same |
| Sampling | temperature 0.7, top_p 0.8, top_k 20, repetition penalty 1.05 (the model's own defaults; `check_model.py` asserted them) | temperature 0.7, top_p 0.9, top_k off (`-1`), repetition penalty 1.0. **The model has no defaults; these values were chosen by us** (close to the Llama-3.1 defaults) |
| `max_tokens`, base seed | 8192, 20261216 | 8192, 20261216 |
| `--max-model-len` | 10240 | 12288 |
| `--chunk` | 32 | 32 |
| `GEN_CONFIG_NAME` | `B` | `B` |

Why the limits differ: the longest Qwen prompt is 1835 tokens (same tokenizer as the AWQ
models), so 10240 is safe. Phi uses a different tokenizer; its longest prompt is **2039 tokens**
(mean 1067, from the job log), and 2039 + 8192 = 10231 would have fitted 10240 only barely, so
12288 was chosen before the job started. Prompts and `max_tokens` are unchanged. `--chunk 32`
writes and `fsync`s every 32 cases and resumes by skipping finished cases (see the AWQ document).
Compared with the Coder-7B run this changes the `--max-model-len` (16384 there), `--chunk` (0
there) and CPU count (8 there); it does not change prompts, seeds or sampling.

Because the models use different sampling values, `hpc/import_hpc_samples.py` must be called for
Phi with `--top-p 0.9 --top-k=-1 --repetition-penalty 1.0`; its defaults are the Qwen values. The
importer takes the values from the raw records when they are present and uses the flags only as a
fallback.

### Guard script

Before the weights are loaded, `check_model.py <snapshot> <eos ids> <token strings> <sampling>`
asserts that (1) `generation_config.json` has the expected EOS ids, (2) the `STOP_IDS` line of
`gen.py` equals them, (3) `config.json` has no `quantization_config`, (4) the sampling values in
`generation_config.json` equal the expected ones (Qwen only; Phi passes `null`), and (5) the
tokenizer maps the ids to the expected token strings. It printed `model guard ok` on the login
node for both snapshots and in the Phi job log (a failed assertion would have stopped the job
before loading).

## Results

| | Qwen2.5-7B-Instruct | Phi-3.5-mini-instruct |
|---|---|---|
| Job state | `COMPLETED 0:0`, 01:04:42 | `COMPLETED 0:0`, 01:07:47 |
| Start-up until generation (import, weights, memory profiling) | about 39 min (job start 18:05:41, profiling done 18:44:33) | about 36 min (job start 19:10:44, profiling done 19:46:17) |
| Weights loaded in | 243.2 s | 106.8 s |
| Memory profiling | 340.4 s | 304.4 s |
| KV concurrency | 16.24x at 10240 | 3.96x at 12288 |
| Generation, three runs (run1 / run2 / run3) | about 25 min (9.6 / 5.6 / 10.0 min) | about 32 min (4.4 / 17.8 / 9.8 min) |
| Records per run | 205 / 205 / 205 | 205 / 205 / 205 |

The generation times are the differences between the end of memory profiling and the last write
time of each `out/run<k>.jsonl` (`ls -l --time-style=full-iso`), so they include a little start-up
work *(inferred)*. Phi run2 is the longest because four of its samples ran to 8192 tokens.
Start-up was shorter than for the AWQ models (about 60 and 70 min), which is plausible
from the smaller weight files and faster file-system reads on the day *(inferred; not
measured)*.

Integrity checks (all three runs of both models): 205 distinct `case_id`s equal to the prompt
file, every `prompt_sha256` equal to the sha256 of the prompt, no empty outputs, no leaked
special tokens (`<|end|>`, `<|im_end|>`, `<|assistant|>` and similar), no non-ASCII characters,
`FINISHED` marker present, `SHA256SUMS` written by the job.

| | run1 | run2 | run3 |
|---|---|---|---|
| **Qwen2.5-7B-Instruct** finish reasons | stop 204, length 1 | stop 205 | stop 204, length 1 |
| tokens min / median / max | 10 / 161 / 8192 | 19 / 135 / 1331 | 19 / 144 / 8192 |
| closed code fence (importer `code_was_fenced`) | 204 / 205 | 205 / 205 | 204 / 205 |
| `stop_reason` | `None` x 205 | `None` x 205 | `None` x 205 |
| **Phi-3.5-mini** finish reasons | stop 205 | stop 201, length 4 | stop 204, length 1 |
| tokens min / median / max | 12 / 130 / 1205 | 16 / 137 / 8192 | 20 / 125 / 8192 |
| closed code fence (importer `code_was_fenced`) | 204 / 205 | 201 / 205 | 203 / 205 |
| `stop_reason` | 32007 x 205 | 32007 x 201, `None` x 4 | 32007 x 203, `None` x 2 |

(`stop_reason` is `None` when vLLM stopped on the model's own EOS, which is the case for
`<|im_end|>` of the Qwen tokenizer, and also for the samples that reached `max_tokens`. In the
Phi job 32007 is not the tokenizer's EOS, so it is reported as the stop reason. Phi run3 has two
`None`: one is the `length` sample, the other is q75716847 (finish reason `stop` after 3161
tokens, see below), which ended on the model's own EOS, probably 32000 *(inferred; not
checked)*.)

`sha256` of the raw files (`out/SHA256SUMS`, written by the job):

```
Qwen2.5-7B-Instruct
2e352f2ed4a3318c8b7db74100a76721b36e6b4383a943818ce962ae2b35f740  run1.jsonl
5ad026f473ff68339c8f65dc623ca3cd018305cdf762478464fe8e9ad811d7c6  run2.jsonl
a13394705a54b362f17764ab82058bd41d6b6a9d857aeecd8cbcf0c42f1535bf  run3.jsonl

Phi-3.5-mini-instruct
7affdcb3847293de07b679c373161ad2ea29e5ef1ab9fa96b1bd0880e65c7839  run1.jsonl
f20eb1ee8d11865beb90ecb9be178f9d848c95cfadc50e4229b09f251c4651ed  run2.jsonl
640ff159d7023f95deb1d9131f2c0642124a1d508b5ae27d39d42893c471486f  run3.jsonl
```

## Degenerate samples: seven hit `max_tokens`, one stopped early

Seven samples (two Qwen, five Phi) ran to 8192 tokens. One more Phi sample (run3, q75716847)
ended after 3161 tokens with `finish_reason` `stop`: it was found because the importer reported
it as unfenced, and it shows the same pattern. All eight were inspected: all are repetition
loops. The case q75716847 appears twice (Phi run2, which hit the limit, and Phi run3); no other
`case_id` does, so apart from that case the failures are not tied to particular cases.

| Model, run | `case_id` | What the text does |
|---|---|---|
| Qwen2.5-7B-Instruct, run1 | q67480710 | a normal `sed` command, then thousands of `\t` characters inside one line |
| Qwen2.5-7B-Instruct, run3 | q74592511 | a normal containerd config, then `..._max_min_max_min_...` repeated within one line |
| Phi-3.5-mini, run2 | q58642878 | the same `chown` line 55 times, then newlines, dots and digits |
| Phi-3.5-mini, run2 | q75716847 | `--cap-add=...` options repeated, then newlines and dots |
| Phi-3.5-mini, run2 | q73394153 | the same `sed` line 50 times, then a run of single quotes |
| Phi-3.5-mini, run2 | q78631941 | the same `rm -rf` line 16 times, then newlines and dots |
| Phi-3.5-mini, run3 | q71671179 | the same `crictl run` line 66 times, then newlines |
| Phi-3.5-mini, run3 | q75716847 | `--cap-add=...` options repeated, then hyphens, underscores, newlines and stray characters; ended with a stop token after 3161 tokens (an opening ` ```bash ` that is never closed) |

The Qwen loops stay inside a single line, so a count of repeated lines does not find them; the
Phi loops repeat whole lines and then collapse into whitespace and punctuation.

**Cause not established.** Candidates are ordinary sampling degeneration (Phi was sampled with no
repetition penalty, Qwen with 1.05) and numerical error from running a bf16 model in fp16 on a
long generation. The data cannot separate them: every one of the eight starts coherently, there
are no empty outputs, and at least 6 of 615 Phi samples (1.0 %) and 2 of 615 Qwen samples (0.3 %)
are affected ("at least": a degenerate sample that ended early inside a closed code fence would
not have been found by the checks used). Re-running these cases in a wider dtype was not possible on the T4 nodes.
These samples are kept as generated: re-sampling failures would change the protocol. In the
benchmark, `extract_code` finds no closed code fence in them and falls back to the whole response
text, exactly as for the length-limited samples of the other models.

One Phi sample (run1, q79297389) finished normally with 107 tokens but has no code fence: two
plain `sudo` commands. It goes through the same `extract_code` fallback and is flagged
`code_was_fenced: false` by the importer.

## Files to keep in the repository

`hpc/raw/qwen2.5-7b-instruct/`: `gen.py`, `job_body.sh`, `check_model.py`, `run.sbatch`,
`c0-q7inst-5890149.out`, `out/run{1,2,3}.jsonl`, `out/SHA256SUMS`.

`hpc/raw/phi-3.5-mini-instruct/`: `gen.py`, `job_body.sh`, `check_model.py`, `run.sbatch`,
`c0-phi35-5890150.out`, `out/run{1,2,3}.jsonl`, `out/SHA256SUMS`.

sha256 of the job files, as printed at the top of the job logs (`run.sbatch` is not printed
by the logs):

```
Qwen2.5-7B-Instruct
3b0b7f9b14b2de772d52333e05f8edaab6ee1a0a1918c3cb2c6996f27678ba07  gen.py
0685138d78d31f9355c1190a46b1881c7dfb0f04acf9aca6f1d65aed70403f62  job_body.sh
5b86cde14321b829e0e964ae10ec859b81e3ed6123f7db3e41df9393439a1e52  check_model.py

Phi-3.5-mini-instruct
c1e9fad8cf72139db1bb7d9780069685757173dcf02e18b1889f2124eef6e9fa  gen.py
c725c3e5859bde7dcac4e0c723efcdb1b41a275e1715b22b60a65981c9de92dd  job_body.sh
5b86cde14321b829e0e964ae10ec859b81e3ed6123f7db3e41df9393439a1e52  check_model.py
```

Not to be copied: `FINISHED`, `__pycache__/` (left by `py_compile`), and `prompts_C0.jsonl` (the
repository already has `hpc/prompts_C0.jsonl` with the same hash).

## How the two job directories were built

Both directories were generated from one shared template in `~/ctrb/_tpl` (`job_body.sh`,
`run.sbatch`, `check_model.py` with `@NAME@`-style placeholders filled in by `sed`). The
`job_body.sh` of each directory in the repository is the filled-in file; the template itself is
not stored.

## Pitfalls specific to these models

- `sed` with `|` as the delimiter breaks when a substituted value contains `|`: the token strings
  `<|end|>` do. The first attempt failed with `unknown option to 's'` after `mkdir` and the
  `gen.py` copy had already succeeded; the directories were completed by re-running only the
  remaining steps with `#` as the delimiter. Check that a half-built directory has an empty
  `job_body.sh` before overwriting it.
- Do not use the `config.json` EOS of Phi-3.5-mini as the only stop token (see above).
- Phi-3.5-mini has no default sampling values: any comparison table must state the values we
  chose.
- Two jobs submitted at the same time were run one after the other by Slurm (both on node604, the
  second starting after the first ended); a `--test-only` check of each job on its own reports an
  immediate start for both.
