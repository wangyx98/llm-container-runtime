# LLM Container Runtime Benchmark

Executable benchmark suite for evaluating LLM-generated shell solutions
against real container runtime environments (containerd, and future
runtimes), built from Stack Overflow questions with reproducible
setup/oracle/cleanup lifecycles.

## Test case lifecycle

Every case follows the same fixed lifecycle:

    reset → setup → precondition oracle → LLM solution → postcondition oracle → cleanup

- **setup** builds a clean, deterministic starting environment
- **precondition** proves the target state does NOT already exist
  (so a PASS later can't be a false positive)
- the LLM-generated solution is executed as-is, unmodified
- **oracle** verifies the postcondition (existence, content correctness,
  and — critically — that the environment wasn't cheated, e.g. a
  container/task getting deleted and recreated instead of mutated in place)
- **cleanup** tears everything down so the next sample starts from the same S0

## Taxonomy

Cases are organized under `cases/<category>/<case_id>/` and
`src/test_suites/<category>/<case_id>.py` by the kind of runtime problem
they exercise:

| # | Category (full name) | Directory keyword |
|---|---|---|
| 1 | Runtime Compatibility | `compatibility` |
| 2 | Configuration Management | `configuration` |
| 3 | Filesystem, Mount & Storage | `filesystem` |
| 4 | Identity, Privilege & Isolation | `isolation` |
| 5 | Networking & Connectivity | `networking` |
| 6 | Diagnostics & Observability | `diagnostics` |

A case is placed in whichever category best matches what it's actually
testing — e.g. SO-75798292 (copying a host file into a running
containerd container's filesystem) lives under `filesystem`, not
`compatibility`, even though it involves a running container, because the thing being exercised is a filesystem/mount operation, not the
container's lifecycle itself.

See [`SO_questions_tasks_mapping.csv`](./SO_questions_tasks_mapping.csv)
for the updated full list of screened Stack Overflow questions and their 6 updated tasks taxonomy mapping.

## Structure

```
llm-container-runtime-benchmark/
├── README.md
├── SO_questions_tasks_mapping.csv
├── conf/
│   └── config.yaml              # timeout, samples_path, results_dir — single source of config
│
├── cases/
│   ├── compatibility/
│   ├── configuration/
│   │  test kit
│   │       ├── setup.sh
│   │       ├── precondition.sh
│   │       ├── reference_solution.sh
│   │       ├── oracle.sh
│   │       ├── cleanup.sh
│   │       └── task.txt
│   ├── filesystem/
│   ├── isolation/
│   ├── networking/
│   └── diagnostics/
│
├── src/
│   ├── cfg_reader/
│   │   └── primary.py           # load(path) -> dict, reads conf/config.yaml
│   ├── utils/
│   │   ├── shell.py             # subprocess wrapper shared by all cases
│   │   └── samples_io.py        # the one place that knows how samples are stored on disk
│   └── test_suites/
│       ├── compatibility/
│       ├── configuration/
│       │   └── q61058619.py     # run_tests(sample, cfg) -> (cases, error_message)
│       ├── filesystem/
│       │   └── q75798292.py     # run_tests(sample, cfg) -> (cases, error_message)
│       │                        # orchestrates the bash scripts above,
│       │                        # does NOT reimplement test logic in Python
│       ├── isolation/
│       │   └── q70714501.py
│       ├── networking/
│       └── diagnostics/
│
├── samples/
│   ├── fixtures/                 # hand-written samples that test the ORACLES, one JSON file
│   │   └── <category>/           # per case: reference_solution, no_op_baseline, naive_*,
│   │       └── <case_id>.json    # cheat_*, alt_valid_* ... (a JSON list of samples)
│   └── generated/                # real LLM outputs, one auto-named file per run (see below):
│       ├── <provider>__<model>__<timestamp>.json
│       ├── pilot/<C0|C1>/<label>/run<k>.json      # one file per independent run (pilot_run.sh)
│       └── full/C0/<model-dir>/run<k>.json    # full C0 evaluation (all cases): one file per independent run
│
├── results/
│   ├── <timestamp>/results.csv  # run_benchmark.py writes here, one folder per run
│   ├── <date>_<model>_run<k>_merged/results.csv  # raw result with re-executed samples substituted (README.txt lists them)
│   ├── manifest.tsv             # pilot_run.sh: condition, label, run number, results.csv path
│   └── pilot_<COND>_report/     # summarize_pilot.py / analyze_passes.py output
│
├── hpc/                          # open-weight models: text is generated on an HPC cluster, scoring stays here
│   ├── prompts_C0.jsonl          # the 205 C0 prompts sent to the cluster
│   ├── import_hpc_samples.py     # raw cluster output -> samples/generated/full/C0/<model-dir>/run<k>.json
│   └── raw/<model-dir>/          # unmodified cluster output (out/run<k>.jsonl), job log, gen.py, job script
│
├── snapshots/C1/                 # <case_id>.txt environment snapshots (make_snapshots.py)
├── docs/
│   ├── task_authoring_checklist.md
│   ├── hpc_easley_setup.md        # open-weight generation on the HPC: environment, parameters, pitfalls
│   ├── experiment_note_C0_full_<model>_run<k>.md   # one record per full run: sample state, execution, fixes, merged result
│   ├── results_C0_<model>.md      # result tables of one model's full C0 evaluation (+ _per_case.csv)
│   └── pilot_C0_failure_summary.md   # failure causes of the C0 pilot (E/K/R/O + validity flag B)
│
├── logs/                         # generation and harness logs, pass@k outputs of the full runs
├── requirements.txt
├── generate_llm_samples.py       # calls a real LLM API (Claude/GPT/HF/OpenAI-compatible) on
│                                  # each case's task.txt, writes samples/generated/...
├── merge_samples.py              # combine several sample files (or directories) into one,
│                                  # for a single run_benchmark.py pass across multiple models
├── migrate_samples.py            # one-time: split the old samples/llm_outputs.json into
│                                  # samples/fixtures/<category>/<case_id>.json (verifies itself)
├── compute_pass_at_1.py          # results.csv -> per-model pass@1 table (real models only),
│                                  # or --fixtures: do the hand-written samples behave as named?
├── compute_pass_at_3.py          # several results.csv (one per independent run) -> pass@1 and
│   compute_pass_at_5.py          # pass@k per model; _5 / _10 are the same script with k = 5 / 10
│   compute_pass_at_10.py
├── env_snapshot.py               # condition C1: read-only environment probes (generic part)
├── make_snapshots.py             # condition C1: one snapshot per case -> snapshots/C1/<case_id>.txt
├── pilot_run.sh                  # one pilot run: generate -> run_benchmark -> results/manifest.tsv
├── summarize_pilot.py            # manifest + results -> results/pilot_<COND>_report/ (tables, failures.csv)
├── analyze_passes.py             # screening metrics for the passing samples -> pass_analysis.csv
├── run_benchmark.py              # top-level driver: loads config + samples, calls the
│                                  # right test_suites module, writes timestamped results
└── run_single_case.py            # run the full 5-stage lifecycle for ONE case only,
                                   # without touching the others (see "Running" below)
```

Empty category folders under `cases/` (nothing to test there yet) keep a
`.gitkeep` placeholder so the taxonomy is visible in the repo even before
every category has a case in it.

`docs/q<id>-<topic>[-<status>].md` are per-question notes: a question that was reviewed but is not
(yet) a case, or a case that needs a remark. The suffix (`not-collected`, `deferred`, `excluded`)
says what was decided; the note says why.

## Running

### All cases / batch mode

```bash
pip install -r requirements.txt
python3 run_benchmark.py
```

By default this reads `conf/config.yaml` and the samples under
`samples/fixtures/` (key `samples_path`; a file or a directory). Choose and
narrow the samples on the command line:

```bash
python3 run_benchmark.py --fixtures                       # every hand-written sample
python3 run_benchmark.py --generated                      # every real-model sample in samples/generated/
python3 run_benchmark.py --samples FILE_OR_DIR [...]      # exactly these files / directories
python3 run_benchmark.py --fixtures --exclude q72392812   # leave a case out
python3 run_benchmark.py --fixtures --category isolation
python3 run_benchmark.py --fixtures --case q66478456,q65393959
python3 run_benchmark.py --fixtures --model "reference_solution,no_op_baseline"   # smoke run
python3 run_benchmark.py --fixtures --model "naive_*"     # --model takes names or patterns
```

Samples are stored one JSON file per case, grouped by category:
`samples/fixtures/<category>/<case_id>.json`, each file a list of
`{case_id, category, model, code}`. A file's path must agree with the
`category` / `case_id` of the samples in it, otherwise the run stops with a
message naming the file. Each row of `results.csv` also records
`sample_kind` (`fixture` for hand-written samples, `model` for real LLM
output from `samples/generated/`), which is what lets `compute_pass_at_1.py`
score real models without the hand-written samples mixed in.

For every sample, it will:
1. `cleanup.sh` (reset environment)
2. `setup.sh`
3. `precondition.sh` (abort this sample if precondition itself fails)
4. run the sample's `code` as a shell snippet
5. `oracle.sh`
6. `cleanup.sh` again

Results are written to a **timestamped** folder so previous runs are never
overwritten: `results/2026-09-08_00-41-12/results.csv`, with columns like
`case_id, category, model, sample_kind, setup_ok, precondition_passed,
solution_executed, oracle_passed, error_message`.

### A single case only

`run_single_case.py` runs the exact same 5-stage lifecycle as
`run_benchmark.py`, but for just one case, without editing any
samples file and without manually running the 4 bash
scripts by hand. It auto-detects which taxonomy category a case belongs
to by scanning `src/test_suites/*/<case_id>.py`, so you never need to
type the category yourself.

```bash
# run the case's reference_solution sample (default if present)
python3 run_single_case.py q61058619

# which samples does the case have?
python3 run_single_case.py q61058619 --list

# run a specific named sample from samples/fixtures/<category>/q61058619.json
python3 run_single_case.py q61058619 --model cheating_allow_all_profile
python3 run_single_case.py q70714501 --model no_op_baseline

# run arbitrary ad-hoc shell code without touching any samples file
python3 run_single_case.py q75798292 --code "echo hello world"
```

It runs exactly one case, so there is no `--exclude` here (that option
belongs to `run_benchmark.py`, which runs many).

It prints the same structured result dict `run_tests()` produces
(`setup_ok`, `precondition_passed`, `oracle_passed`, etc.), a final
PASS/FAIL line, and exits with code `0` on PASS / `1` on FAIL so it can
be used in shell scripts (`if python3 run_single_case.py q61058619; then ...`).
It does not write anything to `results/` — that's what `run_benchmark.py`
is for when you want a persisted, aggregated CSV across many samples.

## Adding a new case

1. Decide which of the 6 taxonomy categories the case belongs to (by what
   it actually exercises, not just "it involves a container").
2. Add `cases/<category>/<case_id>/` with the 4 scripts + `task.txt`.
3. Add `src/test_suites/<category>/<case_id>.py` implementing
   `run_tests(sample, cfg) -> (cases, error_message)` — copy an existing
   one (e.g. `q75798292.py`) and change the script names / `CASE_DIR`.
4. Add `samples/fixtures/<category>/<case_id>.json`: a JSON list of
   `{"case_id", "category", "model", "code"}` samples (reference_solution,
   no_op_baseline, ...). One new file per case — nothing to merge into a
   shared file.
5. Smoke-test just this case with `python3 run_single_case.py <case_id>`
   before running the full batch — much faster than waiting for
   `run_benchmark.py` to cycle through every other case too.

`run_benchmark.py` never needs to change — it dispatches purely by the
`category` + `case_id` fields on each sample.

Before writing `task.txt`, see [`docs/task_authoring_checklist.md`](docs/task_authoring_checklist.md) for common non-capability pitfalls (placeholders, permission ambiguity, tool-choice ambiguity) to avoid baking into new cases.

## Dynamically testing an LLM's problem-solving ability

The harness evaluates solutions by **executing them and checking real
system state** (`oracle.sh`), not by diffing text against
`reference_solution.sh`. `reference_solution.sh` is just one hand-written
way to pass — an LLM can take a completely different approach (different
commands, different tool, different order of operations) and still pass,
as long as the final observable state satisfies the oracle. Conversely, a
solution that looks similar to the reference but leaves the system in the
wrong state will fail. This is what makes the benchmark "dynamic":
correctness is judged by execution, not by resemblance.

To evaluate a real LLM instead of the hand-written baseline/cheating
samples in `samples/fixtures/`, use `generate_llm_samples.py`.
It supports four provider backends via `--provider`, so the same
workflow covers a proprietary API (Claude, ChatGPT) or an open-weight
model (anything on the Hugging Face Inference API, or a self-hosted
vLLM/TGI/Ollama server):

| `--provider` | What it calls | Install | API key |
|---|---|---|---|
| `anthropic` (default) | Claude models, Anthropic Messages API | `pip install anthropic` | `ANTHROPIC_API_KEY` |
| `openai` | GPT models, OpenAI Chat Completions API | `pip install openai` | `OPENAI_API_KEY` |
| `huggingface` | Any open-weight model on the HF Inference API/Providers (Qwen2.5-Coder, Llama-3.1, DeepSeek-Coder, ...) | `pip install huggingface_hub` | `HF_TOKEN` |
| `openai_compatible` | Any server speaking the OpenAI chat-completions wire format at a custom `--base-url` (self-hosted vLLM/TGI/Ollama, a HF Inference Endpoint, OpenRouter, Together, Fireworks, ...) | `pip install openai` | env var named by `--api-key-env` (default `OPENAI_API_KEY`) |

1. Install the one SDK you need and set the matching API key, e.g. for Claude:
```bash
   pip install anthropic
   export ANTHROPIC_API_KEY=...
```
2. Call the model on one case (or all of them) using each case's
   `task.txt` as the prompt. The script extracts the shell command(s) from
   the model's ```bash code block and writes them as a sample:
```bash
   # Claude
   python3 generate_llm_samples.py --provider anthropic \
       --model claude-sonnet-4-5 --case q74317699
   python3 generate_llm_samples.py --provider anthropic \
       --model claude-sonnet-4-5 --all

   # ChatGPT / GPT
   export OPENAI_API_KEY=sk-...
   python3 generate_llm_samples.py --provider openai \
       --model gpt-4o --all

   # An open-weight model via the Hugging Face Inference API
   export HF_TOKEN=hf_...
   python3 generate_llm_samples.py --provider huggingface \
       --model Qwen/Qwen2.5-Coder-32B-Instruct --all

   # A self-hosted / OpenAI-compatible endpoint (vLLM, TGI, Ollama, ...)
   export MY_ENDPOINT_KEY=...
   python3 generate_llm_samples.py --provider openai_compatible \
       --model meta-llama/Llama-3.1-70B-Instruct \
       --base-url https://your-endpoint.example.com/v1 \
       --api-key-env MY_ENDPOINT_KEY --all
```
   **Every run writes to its own new, auto-named file** —
   `samples/generated/<provider>__<model>__<timestamp>.json` — printed
   at the start of the run, e.g.:
```
   samples/generated/anthropic__claude-sonnet-4-5__2026-09-20_21-15-03.json
   samples/generated/openai__gpt-4o__2026-09-20_21-40-11.json
   samples/generated/huggingface__Qwen_Qwen2.5-Coder-32B-Instruct__2026-09-20_22-02-47.json
```
   Nothing is ever silently overwritten this way: a different model, or
   a re-run of the *same* model at a different time, always lands in its
   own file, so every run is automatically kept as a dated backup. Each
   sample inside the file also carries `"provider"`, `"model"`, and
   `"generated_at"` fields, so a file is self-describing even if you
   rename or move it later. (This is kept separate from
   `samples/fixtures/`, which holds the hand-written
   `reference_solution` / `no_op_baseline` / `cheating_*` samples used to
   validate the oracle itself — those files are never touched by this
   script.) Each generated sample is written incrementally (after every
   case, not just at the end), so a `--all` run that fails partway
   through (rate limit, network error) doesn't lose everything already
   collected — check the printed list of failed cases at the end and
   re-run just those with `--case`.

   If you'd rather accumulate several models into one shared file as
   you go (instead of one file per run), pass `--out` explicitly — a
   sample for a `(case_id, model)` pair already in that file is
   replaced, everything else is kept:
```bash
   python3 generate_llm_samples.py --provider anthropic \
       --model claude-sonnet-4-5 --all --out samples/generated/compare.json
   python3 generate_llm_samples.py --provider openai \
       --model gpt-4o --all --out samples/generated/compare.json
```
3. Run the generated sample(s) through the same 5-stage harness, pointing
   `--samples` at whichever file you want to evaluate:
```bash
   # single case
   python3 run_single_case.py q74317699 --model claude-sonnet-4-5 \
       --samples samples/generated/anthropic__claude-sonnet-4-5__2026-09-20_21-15-03.json

   # full batch, one model's run
   python3 run_benchmark.py \
       --samples samples/generated/anthropic__claude-sonnet-4-5__2026-09-20_21-15-03.json

   # every real-model file under samples/generated/ in one pass
   python3 run_benchmark.py --generated
```
   To compare **multiple** models' separate per-run files in one
   `results.csv` (and therefore one `compute_pass_at_1.py` table), merge
   them first with `merge_samples.py` (or skip the merge and use
   `run_benchmark.py --generated`, which reads them all) — it only reads the inputs and
   writes a new combined file, so the individual per-run backups are
   never modified:
```bash
   python3 merge_samples.py \
       samples/generated/anthropic__claude-sonnet-4-5__2026-09-20_21-15-03.json \
       samples/generated/openai__gpt-4o__2026-09-20_21-40-11.json \
       samples/generated/huggingface__Qwen_Qwen2.5-Coder-32B-Instruct__2026-09-20_22-02-47.json \
       --out samples/generated/compare_2026-09-20.json

   python3 run_benchmark.py --samples samples/generated/compare_2026-09-20.json
```
4. Summarize pass@1 across all cases, per model, from the resulting
   `results.csv`:
```bash
   python3 compute_pass_at_1.py --latest
   # or point at a specific run:
   python3 compute_pass_at_1.py results/2026-09-20_12-00-00/results.csv
   # save the summary table too:
   python3 compute_pass_at_1.py --latest --out results/pass_at_1_summary.csv
```
   Each real-model sample is a single, unretried attempt at a case,
   so `oracle_passed` per `(case_id, model)` **is** the pass@1 signal for
   that attempt — `compute_pass_at_1.py` just aggregates it into
   `passed / attempted` per model and lists which case_ids failed.
   Pass `--strict` to also require `setup_ok`/`precondition_passed`,
   excluding cases where the harness environment itself misbehaved
   rather than the model's solution being wrong. Only rows with
   `sample_kind == model` are counted; hand-written fixtures are left out
   (pass `--include-fixtures` to see them in the table anyway).

   To check the **oracles** instead of a model, run the hand-written samples
   and ask whether each behaved as its name promises (`reference_solution`
   and `alt_valid_*` must pass; `no_op_baseline`, `naive_*`, `cheat*`,
   `wrong_*` must fail). It prints one line per role and exits 1 on any
   mismatch:
```bash
   python3 run_benchmark.py --fixtures --exclude q72392812
   python3 compute_pass_at_1.py --latest --fixtures --exclude q72392812
```

`run_single_case.py` and `run_benchmark.py` don't care whether a sample
came from a human or a model — they just run whatever `code` string is
attached to the sample through cleanup → setup → precondition →
`[code]` → oracle → cleanup, exactly as described above.

**Current limitations:**
- Code extraction is a naive regex for the first ```bash/```sh fenced
  block in the response — check the output of a single `--case` run
  before trusting `--all` on a new model. A model that ignores the
  "respond with ONLY a code block" instruction (common on smaller
  open-weight models) may need a stricter prompt or a smarter extractor.
- No retries/backoff beyond the incremental-write safety net above; a
  large `--all` run against many cases can still hit provider rate
  limits mid-run — pass `--sleep <seconds>` to space out calls.
- The Hugging Face Inference API's model availability and routing
  (`--hf-provider`) can change over time; if a call fails with a
  "model not supported by this provider" style error, try
  `--hf-provider hf-inference` explicitly or check the model's page on
  huggingface.co for which Inference Providers currently serve it.

## Full evaluation of one model (all cases, condition C0, three runs)

One model is evaluated on every collected case with the C0 prompt (the task text plus the
passwordless-`sudo` sentence), in three independent runs, with no iteration and no feedback from
the harness. Every model goes through the same steps; only step 1 differs.

1. **Generate** one sample file per run: `samples/generated/full/C0/<model-dir>/run<k>.json`.
   - API models: `generate_llm_samples.py` (see `--help`).
   - Open-weight models: the text is generated on an HPC cluster and imported with
     `hpc/import_hpc_samples.py` (environment, parameters and pitfalls: `docs/hpc_easley_setup.md`).
     The import checks every raw record against `hpc/prompts_C0.jsonl` and applies the same
     `extract_code` as the API path; it refuses to overwrite an existing file.
2. **Prepare the VM.** Run the host check below; it must be clean before every run. Push your work
   first: restoring a snapshot discards the VM's current state, including results that are not
   pushed. If the check is not clean, restore the clean snapshot, pull, and check again.
3. **Run the harness**, one run at a time, inside `tmux` (see the rules under "Running the pilot"):

   ```bash
   python3 run_benchmark.py --samples samples/generated/full/C0/<model-dir>/run<k>.json
   ```

4. **Check the run.** Run the host check again. A solution can damage the host (in one run a
   solution replaced the host's `/var/lib/containerd`, and every later case that needs the host's
   containerd failed in its setup). Look for samples without a verdict (`setup_ok` false). Do not
   edit the raw result: re-execute only those samples with the same code, write the merged result
   to `results/<date>_<model>_run<k>_merged/` (its `README.txt` lists the replaced rows) and record
   it in `docs/experiment_note_C0_full_<model>_run<k>.md`.
5. **Score.** Every `results.csv` is one independent run:

   ```bash
   python3 compute_pass_at_1.py results/<run dir>/results.csv > logs/full_<model>_run<k>_compute.txt
   python3 compute_pass_at_3.py <run1 results.csv> <run2 results.csv> <run3 results.csv> | tee logs/full_<model>_pass_at_3.txt
   python3 compute_pass_at_3.py --by-category <run1 results.csv> <run2 results.csv> <run3 results.csv> | tee logs/full_<model>_pass_at_3_by_category.txt
   ```

**Host check** (read-only). The output of a freshly restored clean snapshot is the reference.
A link at `/var/lib/containerd`, a `/var/lib/containerd.old`, a containerd that is not `active`,
or any `bench*` leftover means the host is damaged.

```bash
ls -ld /var/lib/containerd; ls -d /var/lib/containerd.old 2>&1
systemctl is-active containerd
ls -d /var/lib/kubelet 2>&1
echo "runc containers: $(sudo runc list -q 2>/dev/null | wc -l)"
echo "k8s procs: $(pgrep -cx 'kubelet|k3s|k3s-server')"
echo "app procs: $(pgrep -cx app)"
echo "bench leftovers:"; sudo find /var/lib /tmp /run -maxdepth 1 -name 'bench*'
echo "orphans:"; ps -eo pid,ppid,etime,cmd | awk '$2==1' | grep -E 'sudo|runc|ctr |crictl|nerdctl|podman|docker'
```

### Reproducibility

- **Samples.** Each sample records the model id, provider, condition, `privilege_note`, `tag`,
  temperature, `max_tokens`, `finish_reason` and the unmodified `raw_response`. Open-weight samples
  also record `seed`, `top_p`, `top_k`, `repetition_penalty`, `model_commit` (the exact weights),
  `vllm_version`, `torch_version`, `dtype`, `tensor_parallel_size`, `enforce_eager`, `slurm_job_id`
  and `host`. `finish_reason` values differ between providers (Anthropic: `end_turn` / `length` /
  `refusal`; vLLM: `stop` / `length`).
- **Prompts.** `hpc/prompts_C0.jsonl` is the exact C0 text sent to the open-weight models (205 cases,
  sha256 `eba14628d599e2d82d1e69b6afa6335abeaf5ccdc07d2b37cce2061b738241c0`).
- **Open-weight sampling.** The settings of the model card (temperature, `top_p`, `top_k`,
  repetition penalty), `max_tokens` 8192, and one fixed seed per (run, case); details in
  `docs/hpc_easley_setup.md`.
- **Code extraction.** `extract_code` is not changed between runs, so all runs are processed
  identically. A response cut off inside a code fence has no closing fence: the whole response,
  opening fence included, is executed as it is. Such a script is cut off mid-block and fails either way.
- **Harness side.** The experiment note of each run records the VM snapshot it started from and the
  result of the host check.

## Pilot experiment: C0 baseline, repeated runs, C1 environment snapshot

The pilot checks how well LLM-generated shell solutions pass the executable oracles, and what
extra prompt information changes. It is deliberately small, so every number below carries a
confidence interval and the failures are read case by case (see "Reading the results").

**Pilot scope (C0 baseline)**

| Item | Value |
|---|---|
| Cases | 19 (see `CASES` in `pilot_run.sh`); `q72392812` is excluded because it is x86_64-only and the VM is arm64 |
| Models | `gpt-5.5-2026-04-23` (OpenAI) and `claude-opus-5-5` (Anthropic) |
| Samples | 3 independent runs per model and case, no iteration, no feedback from the harness |
| Metric | pass@1 and pass@3 (unbiased estimator), bootstrap 95 % CI over cases |
| Harness | `--strict`: a sample counts only if `setup_ok` and `precondition_passed` are also true |

| Condition | Prompt |
|---|---|
| C0 | the case's `task.txt` plus one fixed sentence stating that the user has passwordless `sudo` (`--privilege-note`) |
| C1 | C0 + a read-only snapshot of the machine the commands will run on (`snapshots/C1/<case_id>.txt`) |

The snapshot is collected once, before generation, and is identical for every model and every run.
It is input, not interaction: the model never touches the machine.

### Temperature and generation settings

```bash
python3 generate_llm_samples.py --provider anthropic --model <model-id> \
    --cases q74317699,q65650082 --temperature 0.7 --tag C0_run1 --privilege-note \
    --out samples/generated/pilot/C0/claude-opus-5.5/run1.json
```

- `--temperature T` is sent to the API. If a model rejects the parameter, the call is retried
  without it and the sample records `"temperature": null` (the requested value stays in
  `"temperature_requested"`). **In the pilot, temperature could not be set for either model, so
  both ran at the provider default.** GPT-5.5 accepts only its default value. For Claude Opus 5.5
  the Python SDK in use (`anthropic` 2.12.0) has no `temperature` parameter in `Messages.create()`,
  and a direct API call that sends `temperature` returns `invalid_request_error: temperature is
  deprecated for this model`. State this when reporting results; the recorded `temperature` column
  of `results.csv` shows what was applied (`null` = provider default). Controlled-temperature
  comparisons need models that accept the parameter.
- `--tag LABEL` is stored in every sample. It never changes `model`, so `compute_pass_at_*.py`
  still group by model.
- `--cases a,b,c` runs a subset of cases (next to `--case` and `--all`); `--exclude` removes cases.
- `--privilege-note` adds the passwordless-`sudo` sentence to the prompt (the C0 definition above).
- `--snapshot-dir snapshots/C1` selects condition C1. A missing snapshot is an error, never a silent C0.
- `--max-tokens N` (default 2048). OpenAI reasoning models bill reasoning tokens as output tokens,
  so a small limit can cut a response off (`finish_reason: length`, an empty sample). The pilot
  used `--max-tokens 8192` for GPT-5.5; raise it for the full experiment.
- Each sample also records `condition`, `privilege_note`, `max_tokens`, `snapshot_sha256`;
  `results.csv` gets `condition`, `run_tag` and `temperature` columns.
- A failed generation is only printed (exit code 0). Before running the harness, check that every
  case is present in the sample file.

### Storage of repeated runs

One run = one sample file + one `run_benchmark.py` call + one `results.csv`:

```
samples/generated/pilot/<C0|C1>/<label>/run<k>.json     # samples of run k
results/<timestamp>/results.csv                         # harness result of that run
results/manifest.tsv                                    # condition <TAB> label <TAB> run <TAB> results.csv path
```

`<label>` only names the folder; the `model` field inside the samples stays the exact model id,
which is what pass@k groups by. `compute_pass_at_{3,5,10}.py` treat **every `results.csv` as one
independent run**, so the same model in several files means several samples. (`--generated` keeps
only the latest sample per case and model, so do not use it for repeated runs.)

### Running the pilot

```bash
# one run: generate -> run_benchmark -> append to results/manifest.tsv
./pilot_run.sh C0 openai    gpt-5.5-2026-04-23 gpt-5.5         1 --max-tokens 8192
./pilot_run.sh C0 anthropic claude-opus-5-5    claude-opus-5.5 1
# repeat with run numbers 2 and 3

python3 compute_pass_at_3.py $(awk -F'\t' '$1=="C0"{print $4}' results/manifest.tsv) --strict
```

`pilot_run.sh <C0|C1> <provider> <model-id> <label> <run> [extra generate args]` reads these
environment variables: `TEMP` (default 0.7), `CASES` (comma list, default the 19 pilot cases),
`EXCLUDE` (comma list), `PRIVILEGE_NOTE` (default 1; set 0 to leave the sentence out).

Practical rules learned in the pilot:

- Never run two harness processes at once: the cases use fixed container names and `/tmp` directories.
- Start long runs inside `tmux` (detach with Ctrl-b d) so they survive a closed terminal.
- A solution that starts a container with `runc run --detach` (or similar) without redirecting
  its output keeps the harness pipes open until the 180 s timeout, although the container survives
  and the oracle can still pass. The `no_exec_but_pass` column below counts such samples.
- Conditions are compared by passing the `results.csv` files of each condition separately
  (`$1=="C0"` vs `$1=="C1"`); the scripts group by model only.

### Environment snapshot (C1)

```bash
python3 make_snapshots.py --cases q74317699 --verify --print    # inspect one first
python3 make_snapshots.py --cases <the pilot cases>
```

For each case: `cleanup -> setup -> precondition -> snapshot -> cleanup` (no solution, no oracle).
The snapshot is `env_snapshot.py`'s generic part (who the commands run as, host, installed tool
versions) plus the case's optional `snapshot_probe.sh` (runtime state of that case, for example
`cases/compatibility/q74317699/snapshot_probe.sh`). Rules for a probe: read-only; print facts, not
advice; never print what `oracle.sh` checks for or the fix. Volatile values (timestamps, pids) are
normalised, `--verify` collects twice and requires identical text, and a snapshot that repeats a
line of `oracle.sh` / `reference_solution.sh` is refused. Read every snapshot before using it.

### Reading the results

```bash
python3 summarize_pilot.py                # condition C0 (--cond C1, --no-strict also available)
python3 analyze_passes.py --cond C0       # why do the passing samples pass?
```

`summarize_pilot.py` reads `results/manifest.tsv` and writes `results/pilot_<COND>_report/`:

| File | Content |
|---|---|
| `report.md` | pass@1 / pass@3 per model with bootstrap CI, per category, per case, failure stages |
| `per_run.csv` | pass count per (model, run) |
| `per_case.csv` | one row per case: category, results of every run and model |
| `failures.csv` | one row per failed sample: automatic reason, first failing oracle check, last stderr line, the model's code, and an empty `manual_label` column |

The "automatic reason" is only the stage at which a sample failed. The failure **factor** is
assigned by hand in `manual_label`, using orthogonal labels: E (runtime state missing), K (static
knowledge wrong), R (reasoning error), O (output not executable, including truncation), plus a
separate validity flag B for benchmark artifacts (oracle design, under-specified task, flaky
harness) that must not be counted as a model failure.

`analyze_passes.py` is a screening tool for the *passing* samples; it writes
`results/pilot_<COND>_report/pass_analysis.csv`:

| Column | Meaning |
|---|---|
| `pass` | passed / total samples of the case (all models and runs together) |
| `info_cov` | share of the literals in the solutions (paths, names, ports) that already appear in `task.txt`; high = the task hands over the answer |
| `ref_sim` | overlap of tool/subcommand pairs and `--flags` with `reference_solution.sh`; low but passing = another valid approach, read it |
| `runs_agree` | average pairwise similarity of the passing solutions; blank with fewer than 2 passing samples |
| `no_exec_but_pass` | passing samples whose solution did not finish cleanly (timeout, error) |

These columns only say which samples to read first; they do not explain a success by themselves.
Read a few passing solutions of every case, especially those with high `pass` and low `info_cov`.

### Pilot C0 results (19 cases, 3 runs per model, strict)

| Model | pass@1 [95 % CI] | pass@3 [95 % CI] | passes per run (of 19) |
|---|---|---|---|
| Claude Opus 5.5 | 78.9 % [61.4, 93.0] | 89.5 % [73.7, 100.0] | 17 / 14 / 14 |
| GPT-5.5 | 64.9 % [45.6, 84.2] | 73.7 % [52.6, 89.5] | 12 / 13 / 12 |

Treat these as provisional: the failure analysis in
[`docs/pilot_C0_failure_summary.md`](docs/pilot_C0_failure_summary.md) flags at least two cases
(`q61058619`, `q62408028`) whose failures are probably caused by the oracle or the task text and not
by the models. After fixing them, the saved samples can be re-run through the harness without
calling the models again.

## Requirements

Must run inside an environment with the relevant container runtime
actually installed (currently: containerd + runc). No mocking — every
case shells out to real runtime commands. Developed and tested inside a
Multipass Ubuntu 22.04/24.04 VM.

## License

MIT
