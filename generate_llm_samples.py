#!/usr/bin/env python3
"""
Calls an LLM API with each case's task.txt as the prompt, extracts the
shell command(s) it proposes, and writes them as samples into a JSON file
shaped like the per-case files under samples/fixtures/ (a JSON list of
{case_id, category, model, code, ...}) -- so they run through the
SAME five-stage harness (run_single_case.py / run_benchmark.py) as the
hand-written reference_solution / no_op_baseline / cheating_* samples.

Supports four provider backends, chosen with --provider:

  anthropic          Claude models via the Anthropic Messages API
                      (pip install anthropic; export ANTHROPIC_API_KEY=...)

  openai             GPT models via the OpenAI Chat Completions API
                      (pip install openai; export OPENAI_API_KEY=...)

  huggingface         Any open-weight model hosted on the Hugging Face
                      Inference API/Providers (e.g. Qwen2.5-Coder,
                      Llama-3.1, DeepSeek-Coder, ...)
                      (pip install huggingface_hub; export HF_TOKEN=...)

  openai_compatible   Anything that speaks the OpenAI chat-completions
                      wire format at a custom base URL: a self-hosted
                      vLLM/TGI/Ollama server, a HF Inference Endpoint,
                      OpenRouter, Together, Fireworks, etc.
                      (pip install openai; --base-url <url>,
                       optionally --api-key-env <ENV_VAR_NAME>)

Output goes to a SEPARATE file per run by default --
samples/generated/<provider>__<model>__<timestamp>.json -- so successive
runs (different models, or re-runs of the same model at a different
time) never clobber each other or the hand-written baseline samples used
to sanity-check the oracles themselves (samples/fixtures/<category>/<case_id>.json). Every
sample also carries "provider", "model", and "generated_at" fields, so a
run is self-describing even if a file gets renamed or merged later.
Pass --out explicitly to opt back into writing/merging into one shared
file instead (e.g. to accumulate several models into a single file
before running the harness once). See merge_samples.py to combine
several already-generated run files into one for a single
run_benchmark.py pass across multiple models -- or skip merging and run
`python3 run_benchmark.py --generated`, which reads every file under
samples/generated/ itself.

Usage:
    # Claude
    pip install anthropic
    export ANTHROPIC_API_KEY=sk-ant-...
    python3 generate_llm_samples.py --provider anthropic \
        --model claude-sonnet-4-5 --all

    # ChatGPT / GPT
    pip install openai
    export OPENAI_API_KEY=sk-...
    python3 generate_llm_samples.py --provider openai \
        --model gpt-4o --all

    # An open-weight model on the Hugging Face Inference API
    pip install huggingface_hub
    export HF_TOKEN=hf_...
    python3 generate_llm_samples.py --provider huggingface \
        --model Qwen/Qwen2.5-Coder-32B-Instruct --all

    # Any OpenAI-compatible endpoint (self-hosted vLLM, HF Inference
    # Endpoint, OpenRouter, Together, ...)
    pip install openai
    export MY_ENDPOINT_KEY=...
    python3 generate_llm_samples.py --provider openai_compatible \
        --model meta-llama/Llama-3.1-70B-Instruct \
        --base-url https://your-endpoint.example.com/v1 \
        --api-key-env MY_ENDPOINT_KEY --all

Each run prints the exact output path it wrote to, e.g.:
    samples/generated/anthropic__claude-sonnet-4-5__2026-09-20_21-15-03.json

Then run that file's samples through the normal harness:
    python3 run_single_case.py q74317699 --model claude-sonnet-4-5 \
        --samples samples/generated/anthropic__claude-sonnet-4-5__2026-09-20_21-15-03.json

    python3 run_benchmark.py \
        --samples samples/generated/anthropic__claude-sonnet-4-5__2026-09-20_21-15-03.json

...and summarize pass@1 across all cases with:
    python3 compute_pass_at_1.py --latest
"""

import argparse
import hashlib
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT))

CASES_DIR = REPO_ROOT / "cases"
GENERATED_DIR = REPO_ROOT / "samples" / "generated"


def slugify_model(model: str) -> str:
    """Turn a model id like 'Qwen/Qwen2.5-Coder-32B-Instruct' or
    'gpt-4o' into something safe to put in a filename."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", model).strip("_")


def default_out_path(provider: str, model: str, run_timestamp: str, tag: str = "") -> Path:
    """samples/generated/<provider>__<model-slug>__<timestamp>.json --
    one file per run, so nothing ever gets silently overwritten by a
    later run of a different (or the same) model."""
    tag_part = f"__{slugify_model(tag)}" if tag else ""
    return GENERATED_DIR / f"{provider}__{slugify_model(model)}{tag_part}__{run_timestamp}.json"

PROMPT_TEMPLATE = """You are given a real-world container runtime problem reported \
on Stack Overflow. Read the task below and respond with ONLY the shell \
command(s) needed to solve it, inside a single ```bash code block. Do not \
explain your reasoning and do not add any commentary outside the code block.

--- TASK ---
{task}
--- END TASK ---
"""

# C1 = C0 + a read-only snapshot of the machine the commands will run on.
# The first part is byte-for-byte the C0 prompt; only the block below is appended,
# so C0 vs C1 differ by the snapshot and nothing else.
SNAPSHOT_BLOCK = """
--- ENVIRONMENT SNAPSHOT ---
The following was collected, read-only, from the machine where your commands will \
run, right before they run. It describes the machine's current state; it is not \
part of the task text.
{snapshot}
--- END ENVIRONMENT SNAPSHOT ---
"""


# Optional, identical for every model and condition (see docs/task_authoring_checklist.md,
# failure mode 2): the harness runs as a normal user with passwordless sudo, and a model that
# drops `sudo` fails for a reason unrelated to the runtime problem being tested.
PRIVILEGE_NOTE = ("The current user has passwordless sudo. Unless stated otherwise, assume "
                  "container-runtime commands need `sudo`.\n")


def build_prompt(task_text: str, snapshot_text: str | None, privilege_note: bool = False) -> str:
    prompt = PROMPT_TEMPLATE.format(task=task_text)
    if privilege_note:
        prompt = prompt.replace("\n--- TASK ---\n", "\n" + PRIVILEGE_NOTE + "\n--- TASK ---\n", 1)
    if snapshot_text is not None:
        prompt += SNAPSHOT_BLOCK.format(snapshot=snapshot_text.rstrip("\n"))
    return prompt


def load_snapshot(snapshot_dir: Path | None, case_id: str) -> tuple[str | None, str | None]:
    """-> (snapshot text, sha256) or (None, None) when no --snapshot-dir was given.
    With --snapshot-dir a MISSING snapshot is an error (never silently fall back to C0)."""
    if snapshot_dir is None:
        return None, None
    path = snapshot_dir / f"{case_id}.txt"
    if not path.exists():
        raise FileNotFoundError(f"no snapshot for {case_id}: {path} (run make_snapshots.py first)")
    text = path.read_text(encoding="utf-8")
    return text, hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def with_temperature(create_fn, kwargs: dict, args):
    """Call create_fn(**kwargs), adding temperature when --temperature was given.
    Some reasoning models only accept their default temperature; if the API rejects the
    parameter, retry once without it. args.temperature_applied records what was really
    used (None = the provider default), and ends up in the sample as "temperature"."""
    args.temperature_applied = None
    if args.temperature is None:
        return create_fn(**kwargs)
    try:
        resp = create_fn(**kwargs, temperature=args.temperature)
        args.temperature_applied = args.temperature
        return resp
    except Exception as exc:
        if "temperature" not in str(exc).lower():
            raise
        print(f"!!! {args.model} rejected temperature={args.temperature}; retrying with the "
              f"provider default ({exc})", file=sys.stderr)
        return create_fn(**kwargs)


def openai_style_create(client, kwargs: dict, args):
    """chat.completions.create with temperature handling, and with max_tokens swapped for
    max_completion_tokens when the model rejects max_tokens (newer reasoning models do)."""
    def create(**kw):
        try:
            return client.chat.completions.create(max_tokens=args.max_tokens, **kw)
        except Exception as exc:
            if "max_tokens" in str(exc) and "max_completion_tokens" in str(exc):
                return client.chat.completions.create(max_completion_tokens=args.max_tokens, **kw)
            raise
    return with_temperature(create, kwargs, args)


def find_all_case_ids():
    """Discover (category, case_id) pairs from cases/<category>/<case_id>/task.txt."""
    result = []
    for task_file in sorted(CASES_DIR.glob("*/*/task.txt")):
        category = task_file.parent.parent.name
        case_id = task_file.parent.name
        result.append((category, case_id))
    return result


# ---------------------------------------------------------------------------
# provider backends -- each takes (model, prompt, args) and returns
# (text, finish_reason). finish_reason is normalized to "stop" (model ended
# naturally), "length" (hit max_tokens and got cut off mid-response -- a
# strong signal that a "no code block found" extraction failure downstream
# is a token-budget problem, not a model-capability problem), or None if the
# provider didn't report one. Imports are lazy so installing one SDK doesn't
# require the others.
# ---------------------------------------------------------------------------

def call_anthropic(model: str, prompt: str, args) -> tuple[str, str | None]:
    """Anthropic Messages API. Reads ANTHROPIC_API_KEY from the environment."""
    import anthropic  # pip install anthropic

    client = anthropic.Anthropic()
    resp = with_temperature(client.messages.create, dict(
        model=model,
        max_tokens=args.max_tokens,
        messages=[{"role": "user", "content": prompt}],
    ), args)
    text = "".join(block.text for block in resp.content if block.type == "text")
    u = getattr(resp, "usage", None)
    args.last_usage = {"input_tokens": getattr(u, "input_tokens", None),
                       "output_tokens": getattr(u, "output_tokens", None),
                       "block_types": [b.type for b in resp.content]}
    # Anthropic's own stop_reason is already "end_turn" / "max_tokens" / etc.
    finish_reason = "length" if resp.stop_reason == "max_tokens" else resp.stop_reason
    return text, finish_reason


def call_openai(model: str, prompt: str, args) -> tuple[str, str | None]:
    """OpenAI Chat Completions API. Reads OPENAI_API_KEY from the environment."""
    from openai import OpenAI  # pip install openai

    client = OpenAI()
    resp = openai_style_create(client, dict(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    ), args)
    choice = resp.choices[0]
    return choice.message.content or "", choice.finish_reason


def call_huggingface(model: str, prompt: str, args) -> tuple[str, str | None]:
    """Hugging Face Inference API/Providers, via huggingface_hub's chat-completions
    interface (works for instruction-tuned open models regardless of which
    backend HF routes the request to). Reads HF_TOKEN from the environment
    unless --hf-token-env names a different variable."""
    import os

    from huggingface_hub import InferenceClient  # pip install huggingface_hub

    token_env = args.hf_token_env or "HF_TOKEN"
    token = os.environ.get(token_env)
    if not token:
        raise RuntimeError(f"environment variable {token_env} is not set")

    client = InferenceClient(model=model, token=token, provider=args.hf_provider or "auto")
    resp = with_temperature(client.chat_completion, dict(
        messages=[{"role": "user", "content": prompt}],
        max_tokens=args.max_tokens,
    ), args)
    choice = resp.choices[0]
    return choice.message.content or "", getattr(choice, "finish_reason", None)


def call_openai_compatible(model: str, prompt: str, args) -> tuple[str, str | None]:
    """Any server speaking the OpenAI chat-completions wire format at a
    custom base URL -- self-hosted vLLM/TGI/Ollama, a HF Inference
    Endpoint, OpenRouter, Together, Fireworks, etc."""
    import os

    from openai import OpenAI  # pip install openai

    if not args.base_url:
        raise RuntimeError("--base-url is required for --provider openai_compatible")

    key_env = args.api_key_env or "OPENAI_API_KEY"
    api_key = os.environ.get(key_env, "not-needed")  # some local servers don't check it

    client = OpenAI(base_url=args.base_url, api_key=api_key)
    resp = openai_style_create(client, dict(
        model=model,
        messages=[{"role": "user", "content": prompt}],
    ), args)
    choice = resp.choices[0]
    return choice.message.content or "", choice.finish_reason


PROVIDERS = {
    "anthropic": call_anthropic,
    "openai": call_openai,
    "huggingface": call_huggingface,
    "openai_compatible": call_openai_compatible,
}


def extract_code(response_text: str) -> tuple[str, bool]:
    """Pull the first ```bash/```sh/``` fenced block out of the response.
    Falls back to the raw response text if no CLOSED fenced block is found
    (a common failure mode for smaller/less instruction-following models:
    no code fence at all, or a fence that never closes because the
    response got cut off by max_tokens). Returns (code, was_fenced) so the
    caller can flag the fallback case -- code extracted this way is often
    not valid, executable shell on its own (it may still contain prose,
    an unclosed fence marker, or multiple mixed blocks)."""
    m = re.search(r"```(?:bash|sh)?\s*\n(.*?)```", response_text, re.DOTALL)
    if m:
        return m.group(1).strip(), True
    return response_text.strip(), False


def load_existing_samples(path: Path) -> list:
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return []


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--provider", default="anthropic", choices=sorted(PROVIDERS.keys()),
                         help="which API backend to call (default: anthropic)")
    parser.add_argument("--model", required=True,
                         help="model name/id, e.g. claude-sonnet-4-5, gpt-4o, "
                              "Qwen/Qwen2.5-Coder-32B-Instruct")
    parser.add_argument("--case", default=None, help="run a single case_id, e.g. q74317699")
    parser.add_argument("--cases", default=None,
                         help="comma-separated case_id(s) to run, e.g. q74317699,q65650082 "
                              "(a subset without looping over --case)")
    parser.add_argument("--all", action="store_true", help="run every case found under cases/")
    parser.add_argument("--exclude", default=None,
                         help="comma-separated case_id(s) to skip when using --all, e.g. "
                              "--exclude q72392812 to skip a case whose reference solution "
                              "is architecture-specific (e.g. gVisor/runsc x86_64-only) and "
                              "can't run on this machine")
    parser.add_argument("--out", default=None,
                         help="output samples file. Default: a fresh, auto-named file per run "
                              "-- samples/generated/<provider>__<model>__<timestamp>.json -- so "
                              "different models and different runs are always kept as separate "
                              "backups. Pass this explicitly to merge into one shared file "
                              "instead (matching (case_id, model) entries are replaced, others "
                              "are kept).")
    parser.add_argument("--max-tokens", type=int, default=2048,
                         help="max_tokens for the model's response (default: 2048). If a "
                              "sample's finish_reason comes back 'length' and/or extraction "
                              "falls back to the raw (unfenced) response, the response was "
                              "likely cut off before finishing its ```bash block -- raise this.")
    parser.add_argument("--base-url", default=None,
                         help="(--provider openai_compatible only) base URL of the API server")
    parser.add_argument("--api-key-env", default=None,
                         help="(--provider openai_compatible only) env var holding the API key "
                              "(default: OPENAI_API_KEY)")
    parser.add_argument("--hf-provider", default=None,
                         help="(--provider huggingface only) which HF Inference Provider to "
                              "route to, e.g. together, fireworks-ai, hf-inference "
                              "(default: auto)")
    parser.add_argument("--hf-token-env", default=None,
                         help="(--provider huggingface only) env var holding the HF token "
                              "(default: HF_TOKEN)")
    parser.add_argument("--temperature", type=float, default=None,
                         help="sampling temperature sent to the API (default: not sent, so the "
                              "provider's own default applies). Fix it for every model and write "
                              "it in the paper. If a model rejects the parameter the call is "
                              "retried without it and the sample records \"temperature\": null.")
    parser.add_argument("--tag", default="",
                         help="free-text run label, e.g. C0_run1. Stored in every sample as "
                              "\"tag\" and added to the default file name; it never changes "
                              "the \"model\" field, so pass@k scripts still group by model.")
    parser.add_argument("--privilege-note", action="store_true",
                         help="add one fixed sentence to the prompt saying the user has passwordless "
                              "sudo and container-runtime commands need it. Use it for every model "
                              "and condition of an experiment or for none; recorded in the samples.")
    parser.add_argument("--snapshot-dir", default=None,
                         help="condition C1: directory holding <case_id>.txt environment "
                              "snapshots (made by make_snapshots.py). The snapshot is appended "
                              "to the prompt. Without it the prompt is plain C0.")
    parser.add_argument("--cases-file", default=None,
                         help="file with one case_id per line; the order of the file is the order of generation\n")
    parser.add_argument("--skip-existing", action="store_true",
                         help="do not ask again for a case that already has a sample of this model in --out (resume after a stop)")
    parser.add_argument("--price-in", type=float, default=None, help="USD per million input tokens (for the cost printout)")
    parser.add_argument("--price-out", type=float, default=None, help="USD per million output tokens (for the cost printout)")
    parser.add_argument("--stop-after-usd", type=float, default=None,
                         help="stop before the next call once the printed running cost reaches this amount (needs --price-in and --price-out)")
    parser.add_argument("--sleep", type=float, default=0.0,
                         help="seconds to sleep between calls, to stay under provider rate limits")
    args = parser.parse_args()

    if args.cases_file:
        if args.cases:
            parser.error("use --cases or --cases-file, not both")
        args.cases = ",".join(l.strip() for l in Path(args.cases_file).read_text().splitlines()
                              if l.strip() and not l.startswith("#"))
    if args.stop_after_usd is not None and (args.price_in is None or args.price_out is None):
        parser.error("--stop-after-usd needs --price-in and --price-out")
    if not args.case and not args.cases and not args.all:
        parser.error("pass --case <id>, --cases <id,id,...> or --all")

    all_cases = find_all_case_ids()
    if args.case:
        targets = [(cat, cid) for cat, cid in all_cases if cid == args.case]
        if not targets:
            parser.error(f"case_id '{args.case}' not found under {CASES_DIR}")
    elif args.cases:
        wanted = [c.strip() for c in args.cases.split(",") if c.strip()]
        unknown = [c for c in wanted if c not in {cid for _, cid in all_cases}]
        if unknown:
            parser.error(f"case_id(s) not found under {CASES_DIR}: {unknown}")
        by_id = {cid: (cat, cid) for cat, cid in all_cases}
        targets = [by_id[c] for c in dict.fromkeys(wanted)] if args.cases_file else [(cat, cid) for cat, cid in all_cases if cid in set(wanted)]
    else:
        targets = all_cases

    exclude_ids = {c.strip() for c in args.exclude.split(",")} if args.exclude else set()
    if exclude_ids:
        skipped = [cid for _, cid in targets if cid in exclude_ids]
        targets = [(cat, cid) for cat, cid in targets if cid not in exclude_ids]
        unknown = exclude_ids - {cid for _, cid in all_cases}
        if unknown:
            print(f"warning: --exclude named case_id(s) not found under {CASES_DIR}: {sorted(unknown)}",
                  file=sys.stderr)
        if skipped:
            print(f"skipping {len(skipped)} excluded case(s): {skipped}\n")

    run_timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    out_path = Path(args.out) if args.out else default_out_path(args.provider, args.model, run_timestamp, args.tag)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    samples = load_existing_samples(out_path)
    print(f"writing samples to: {out_path}\n")

    call_fn = PROVIDERS[args.provider]
    failures = []
    snapshot_dir = Path(args.snapshot_dir) if args.snapshot_dir else None
    condition = "C1" if snapshot_dir else "C0"
    print(f"condition: {condition}   temperature requested: {args.temperature}   tag: {args.tag or '-'}\n")

    running_usd = 0.0
    for i, (category, case_id) in enumerate(targets):
        if args.skip_existing and any(s["case_id"] == case_id and s.get("model") == args.model for s in samples):
            print(f"=== {case_id}: already in {out_path.name}, skipped ===")
            continue
        if args.stop_after_usd is not None and running_usd >= args.stop_after_usd:
            print(f"!!! stopping before {case_id}: running cost ${running_usd:.3f} reached --stop-after-usd {args.stop_after_usd}", file=sys.stderr)
            break
        task_path = CASES_DIR / category / case_id / "task.txt"
        task_text = task_path.read_text(encoding="utf-8")
        try:
            snapshot_text, snapshot_sha = load_snapshot(snapshot_dir, case_id)
        except FileNotFoundError as exc:
            print(f"!!! {exc}\n", file=sys.stderr)
            failures.append((case_id, str(exc)))
            continue
        prompt = build_prompt(task_text, snapshot_text, args.privilege_note)

        print(f"=== [{args.provider}:{args.model}] asking for a solution to {case_id} ({category}) ===")
        args.last_usage = None
        try:
            response_text, finish_reason = call_fn(args.model, prompt, args)
            usage = args.last_usage
            if usage and usage.get("input_tokens") is not None and args.price_in is not None and args.price_out is not None:
                cost = (usage["input_tokens"] * args.price_in + (usage["output_tokens"] or 0) * args.price_out) / 1e6
                running_usd += cost
                usage["cost_usd_estimate"] = round(cost, 5)
                print(f"usage: in {usage['input_tokens']} out {usage['output_tokens']} = ${cost:.4f}; running total ${running_usd:.3f}")
            elif usage:
                print(f"usage: {usage}")
            code, was_fenced = extract_code(response_text)
            print(f"--- extracted code (fenced={was_fenced}, finish_reason={finish_reason}) ---\n"
                  f"{code}\n----------------------\n")
            if finish_reason == "length":
                print(f"!!! WARNING: {case_id}'s response was cut off by the token limit "
                      f"(finish_reason=length) -- the model likely hadn't finished its answer. "
                      f"Re-run with a higher --max-tokens (currently {args.max_tokens}).\n",
                      file=sys.stderr)
            elif not was_fenced:
                print(f"!!! WARNING: {case_id}'s response had no closed ```bash/```sh code "
                      f"block -- 'code' below is the RAW response text, which is often not "
                      f"directly executable (may contain prose, be truncated, or use a "
                      f"different format). Inspect it before trusting the result.\n",
                      file=sys.stderr)
        except Exception as exc:
            print(f"!!! call failed for {case_id}: {exc}\n", file=sys.stderr)
            failures.append((case_id, str(exc)))
            if i < len(targets) - 1 and args.sleep:
                time.sleep(args.sleep)
            continue

        # replace any existing sample for this (case_id, model) pair, else append
        samples = [
            s for s in samples
            if not (s["case_id"] == case_id and s.get("model") == args.model)
        ]
        samples.append({
            "case_id": case_id,
            "category": category,
            "model": args.model,
            "provider": args.provider,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "condition": condition,
            "privilege_note": args.privilege_note,
            "tag": args.tag,
            "temperature": getattr(args, "temperature_applied", None),
            "temperature_requested": args.temperature,
            "max_tokens": args.max_tokens,
            "snapshot_sha256": snapshot_sha,
            "code": code,
            "code_was_fenced": was_fenced,
            "finish_reason": finish_reason,
            "usage": usage,
            "raw_response": response_text,
        })

        # write after every case, not just at the end, so a crash/rate-limit
        # partway through an --all run doesn't lose everything collected so far
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(samples, f, indent=2, ensure_ascii=False)

        if i < len(targets) - 1 and args.sleep:
            time.sleep(args.sleep)

    print(f"wrote {len(samples)} total sample(s) to {out_path}")

    this_run = [s for s in samples if s.get("model") == args.model and s.get("provider") == args.provider]
    unfenced = [s["case_id"] for s in this_run if s.get("code_was_fenced") is False]
    truncated = [s["case_id"] for s in this_run if s.get("finish_reason") == "length"]
    if unfenced or truncated:
        print(f"\nDiagnostics for this run ({args.provider}:{args.model}):")
        if truncated:
            print(f"  - {len(truncated)} case(s) got cut off by --max-tokens {args.max_tokens} "
                  f"(finish_reason=length): {truncated}")
            print(f"    -> these are very likely to fail the harness regardless of the model's "
                  f"actual ability; re-run just these with a higher --max-tokens before "
                  f"drawing any pass@1 conclusions from them.")
        if unfenced:
            print(f"  - {len(unfenced)} case(s) had no closed ```bash code block, so 'code' is "
                  f"the raw response text: {unfenced}")
            print(f"    -> check samples/generated/.../raw_response for these -- if the model "
                  f"just didn't follow the fencing instruction, the extracted 'code' may still "
                  f"be mostly-valid shell with stray prose mixed in (worth a manual look before "
                  f"assuming a genuine solution failure).")

    if failures:
        print(f"\n{len(failures)} case(s) FAILED to generate a sample (left untouched in the output):")
        for case_id, err in failures:
            print(f"  - {case_id}: {err}")


if __name__ == "__main__":
    main()
