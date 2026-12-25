import json, os, sys
m = sys.argv[1]
gc = json.load(open(os.path.join(m, "generation_config.json")))
cfg = json.load(open(os.path.join(m, "config.json")))
print("generation_config:", dict((k, gc.get(k)) for k in ("eos_token_id", "temperature", "top_p", "top_k", "repetition_penalty")))
q = cfg.get("quantization_config") or {}
print("quantization_config:", q)
eos = gc["eos_token_id"]
eos = sorted(eos if isinstance(eos, list) else [eos])
assert eos == [151643, 151645], "eos_token_id differs from gen.py STOP_IDS: %s" % eos
assert q.get("quant_method") == "awq" and q.get("bits") == 4, "not a 4-bit AWQ checkpoint"
for k, v in (("temperature", 0.7), ("top_p", 0.8), ("top_k", 20), ("repetition_penalty", 1.05)):
    assert gc.get(k) == v, "generation_config %s=%r, expected %r" % (k, gc.get(k), v)
print("model guard ok")
