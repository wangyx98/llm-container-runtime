#!/usr/bin/env python3
"""C0 generation with vLLM on Easley. Text generation only; resumable."""
import argparse, hashlib, json, os, socket, sys
from collections import Counter
from datetime import datetime, timezone

STOP_IDS = [128001, 128008, 128009]  # Llama 3.1: <|end_of_text|>, <|eom_id|>, <|eot_id|> (generation_config.json eos_token_id)


def seed_for(base, run, case_id):
    h = hashlib.sha256(f"{base}:{run}:{case_id}".encode()).digest()
    return int.from_bytes(h[:8], "big") % (2**31 - 1)


def read_rows(path, limit):
    with open(path, encoding="utf-8") as f:
        rows = [json.loads(l) for l in f if l.strip()]
    return rows[:limit] if limit else rows


def done_ids(path):
    ids = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                try:
                    ids.add(json.loads(line)["case_id"])
                except Exception:
                    pass  # a half-written last line is ignored
    return ids


def open_append(path):
    f = open(path, "a", encoding="utf-8")
    if os.path.getsize(path) > 0:
        with open(path, "rb") as g:
            g.seek(-1, 2)
            if g.read(1) != b"\n":
                f.write("\n")
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-dir", required=True)
    ap.add_argument("--prompts", required=True)
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--runs", type=int, nargs="+", default=[1, 2, 3])
    ap.add_argument("--base-seed", type=int, default=20261216)
    ap.add_argument("--temperature", type=float, default=0.6)  # Llama-3.1-8B-Instruct generation_config.json
    ap.add_argument("--top-p", type=float, default=0.9)
    ap.add_argument("--top-k", type=int, default=-1)  # -1 = off
    ap.add_argument("--repetition-penalty", type=float, default=1.0)
    ap.add_argument("--max-tokens", type=int, default=8192)
    ap.add_argument("--max-model-len", type=int, default=16384)
    ap.add_argument("--tp", type=int, default=2)
    ap.add_argument("--chunk", type=int, default=0, help="0 = whole run in one batch")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--enforce-eager", action="store_true")
    args = ap.parse_args()

    import torch
    import vllm
    from vllm import LLM, SamplingParams

    rows = read_rows(args.prompts, args.limit)
    os.makedirs(args.outdir, exist_ok=True)
    meta = {
        "model_dir": args.model_dir,
        "model_commit": os.path.basename(args.model_dir.rstrip("/")),
        "vllm_version": vllm.__version__,
        "torch_version": torch.__version__,
        "dtype": "float16",
        "tensor_parallel_size": args.tp,
        "max_model_len": args.max_model_len,
        "enforce_eager": args.enforce_eager,
        "host": socket.gethostname(),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID"),
        "gen_config_name": os.environ.get("GEN_CONFIG_NAME"),
        "vllm_env": {k: v for k, v in os.environ.items() if k.startswith("VLLM_")},
        "base_seed": args.base_seed,
        "stop_token_ids": STOP_IDS,
    }

    llm = LLM(model=args.model_dir, dtype="float16", tensor_parallel_size=args.tp,
              max_model_len=args.max_model_len, gpu_memory_utilization=0.90,
              enforce_eager=args.enforce_eager, seed=args.base_seed,
              distributed_executor_backend="mp", disable_custom_all_reduce=True)

    try:
        tok = llm.get_tokenizer()
        lens = [len(tok.apply_chat_template([{"role": "user", "content": r["prompt"]}],
                                            add_generation_prompt=True, tokenize=True))
                for r in rows]
        print(f"prompt tokens: max={max(lens)} mean={sum(lens)/len(lens):.0f}", flush=True)
        if max(lens) + args.max_tokens > args.max_model_len:
            print("WARNING: some prompt + max_tokens exceeds max_model_len", flush=True)
    except Exception as e:
        print("prompt length check skipped:", e, flush=True)

    for run in args.runs:
        path = os.path.join(args.outdir, f"run{run}.jsonl")
        done = done_ids(path)
        todo = [r for r in rows if r["case_id"] not in done]
        print(f"run {run}: {len(done)} done, {len(todo)} to do", flush=True)
        step = args.chunk if args.chunk > 0 else max(len(todo), 1)
        for i in range(0, len(todo), step):
            batch = todo[i:i + step]
            msgs = [[{"role": "user", "content": r["prompt"]}] for r in batch]
            seeds = [seed_for(args.base_seed, run, r["case_id"]) for r in batch]
            sps = [SamplingParams(temperature=args.temperature, top_p=args.top_p,
                                  top_k=args.top_k, repetition_penalty=args.repetition_penalty,
                                  max_tokens=args.max_tokens, seed=s, stop_token_ids=STOP_IDS)
                   for s in seeds]
            outs = llm.chat(msgs, sps, use_tqdm=False)
            now = datetime.now(timezone.utc).isoformat()
            with open_append(path) as f:
                for r, s, o in zip(batch, seeds, outs):
                    c = o.outputs[0]
                    rec = {
                        "case_id": r["case_id"], "category": r["category"], "run": run,
                        "prompt_sha256": hashlib.sha256(r["prompt"].encode("utf-8")).hexdigest(),
                        "raw_text": c.text, "finish_reason": c.finish_reason,
                        "stop_reason": None if c.stop_reason is None else str(c.stop_reason),
                        "n_prompt_tokens": len(o.prompt_token_ids),
                        "n_output_tokens": len(c.token_ids),
                        "seed": s, "temperature": args.temperature, "top_p": args.top_p,
                        "top_k": args.top_k, "repetition_penalty": args.repetition_penalty,
                        "max_tokens": args.max_tokens, "generated_at": now, **meta,
                    }
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
                os.fsync(f.fileno())
        with open(path, encoding="utf-8") as f:
            recs = [json.loads(l) for l in f if l.strip()]
        print(f"run {run} finished: {len(recs)} records, finish_reason =",
              dict(Counter(x["finish_reason"] for x in recs)), flush=True)


if __name__ == "__main__":
    main()
