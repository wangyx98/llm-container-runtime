#!/usr/bin/env python3
"""Convert raw vLLM generation records (one run, JSONL, produced on the HPC by
gen.py) into a benchmark samples file (JSON list) that run_benchmark.py reads.

Generation happens on the HPC; execution/grading stays in the VM. This script
is the only bridge: it verifies the raw file against the prompts file, applies
the SAME code extraction as generate_llm_samples.py, and writes one run file.

Fails closed: any mismatch aborts before anything is written, and an existing
output file is never overwritten.
"""
import argparse, hashlib, importlib.util, json, sys, collections
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def load_generator():
    path = REPO / "generate_llm_samples.py"
    if not path.exists():
        sys.exit(f"cannot find {path}")
    spec = importlib.util.spec_from_file_location("generate_llm_samples", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_jsonl(p):
    rows = []
    with open(p, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError as e:
                    sys.exit(f"{p}: line {n} is not valid JSON ({e})")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True, help="raw run JSONL from the HPC (out/runN.jsonl)")
    ap.add_argument("--prompts", required=True, help="prompts_C0.jsonl used for generation")
    ap.add_argument("--model", required=True, help="model name label, e.g. Qwen/Qwen2.5-Coder-7B-Instruct")
    ap.add_argument("--tag", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--provider", default="vllm")
    ap.add_argument("--condition", default="C0")
    ap.add_argument("--allow-partial", action="store_true", help="accept a raw file missing some cases")
    # used ONLY if a raw record lacks the field; a note is printed when that happens
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--top-p", type=float, default=0.8)
    ap.add_argument("--top-k", type=int, default=20)
    ap.add_argument("--repetition-penalty", type=float, default=1.05)
    ap.add_argument("--max-tokens", type=int, default=8192)
    args = ap.parse_args()

    out = Path(args.out)
    if out.exists():
        sys.exit(f"refusing to overwrite existing {out}")
    g = load_generator()

    prompts = read_jsonl(args.prompts)
    pmap = {}
    for p in prompts:
        if p["case_id"] in pmap:
            sys.exit(f"duplicate case_id in prompts: {p['case_id']}")
        pmap[p["case_id"]] = p
    raw = read_jsonl(args.raw)

    seen, problems = set(), []
    for r in raw:
        cid = r.get("case_id")
        if cid not in pmap:
            problems.append(f"unknown case_id {cid}")
            continue
        if cid in seen:
            problems.append(f"duplicate case_id {cid}")
        seen.add(cid)
        want = hashlib.sha256(pmap[cid]["prompt"].encode("utf-8")).hexdigest()
        if r.get("prompt_sha256") != want:
            problems.append(f"prompt hash mismatch for {cid}")
        if not isinstance(r.get("raw_text"), str):
            problems.append(f"missing raw_text for {cid}")
    runs = {r.get("run") for r in raw}
    if len(runs) != 1:
        problems.append(f"raw file mixes run numbers: {sorted(map(str, runs))}")
    missing = [c for c in pmap if c not in seen]
    if missing and not args.allow_partial:
        problems.append(f"{len(missing)} prompt case(s) missing from raw file, e.g. {missing[:3]}")
    if problems:
        print("ABORT, nothing written:")
        for p in problems[:20]:
            print("  -", p)
        sys.exit(1)

    by_id = {r["case_id"]: r for r in raw}
    notes = collections.Counter()

    def pick(r, key, default):
        v = r.get(key)
        if v is None:
            notes[key] += 1
            return default
        return v

    samples = []
    for p in prompts:
        r = by_id.get(p["case_id"])
        if r is None:
            continue
        code, fenced = g.extract_code(r["raw_text"])
        temp = pick(r, "temperature", args.temperature)
        s = {
            "case_id": p["case_id"],
            "category": p["category"],
            "model": args.model,
            "provider": args.provider,
            "generated_at": r.get("generated_at"),
            "condition": args.condition,
            "privilege_note": True,
            "tag": args.tag,
            "temperature": temp,
            "temperature_requested": temp,
            "max_tokens": pick(r, "max_tokens", args.max_tokens),
            "snapshot_sha256": None,
            "code": code,
            "code_was_fenced": fenced,
            "finish_reason": r.get("finish_reason"),
            "raw_response": r["raw_text"],
            # provenance (extra keys; the harness ignores them)
            "run": r.get("run"),
            "seed": r.get("seed"),
            "top_p": pick(r, "top_p", args.top_p),
            "top_k": pick(r, "top_k", args.top_k),
            "repetition_penalty": pick(r, "repetition_penalty", args.repetition_penalty),
            "stop_reason": r.get("stop_reason"),
            "n_prompt_tokens": r.get("n_prompt_tokens"),
            "n_output_tokens": r.get("n_output_tokens"),
            "prompt_sha256": r.get("prompt_sha256"),
        }
        for k in ("model_commit", "vllm_version", "torch_version", "dtype",
                  "tensor_parallel_size", "max_model_len", "enforce_eager",
                  "gen_config_name", "vllm_env", "slurm_job_id", "host", "base_seed"):
            s[k] = r.get(k)
        samples.append(s)

    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "x", encoding="utf-8") as f:
        json.dump(samples, f, indent=2, ensure_ascii=False)
    sha = hashlib.sha256(out.read_bytes()).hexdigest()

    fr = collections.Counter(s["finish_reason"] for s in samples)
    unfenced = [s["case_id"] for s in samples if s["code_was_fenced"] is False]
    empty = [s["case_id"] for s in samples if not s["code"].strip()]
    trunc = [s["case_id"] for s in samples if s["finish_reason"] == "length"]
    print(f"wrote {len(samples)} samples to {out}")
    print(f"sha256 {sha}")
    print(f"finish_reason {dict(fr)}")
    print(f"unfenced (fallback to whole response): {len(unfenced)} {unfenced[:10]}")
    print(f"empty code: {len(empty)} {empty[:10]}")
    print(f"truncated (length): {len(trunc)} {trunc[:10]}")
    if notes:
        print("NOTE raw records lacked these fields; CLI defaults were used:", dict(notes))
    if missing:
        print(f"NOTE partial: {len(missing)} case(s) not in raw file")


if __name__ == "__main__":
    main()
