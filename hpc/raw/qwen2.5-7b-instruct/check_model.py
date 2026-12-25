import json, re, sys
snap = sys.argv[1]
eos_exp = json.loads(sys.argv[2]); toks_exp = json.loads(sys.argv[3]); samp_exp = json.loads(sys.argv[4])
gc = json.load(open(f"{snap}/generation_config.json")); cfg = json.load(open(f"{snap}/config.json"))
eos = gc["eos_token_id"]; eos = eos if isinstance(eos, list) else [eos]
assert sorted(eos) == sorted(eos_exp), ("generation_config eos", eos, eos_exp)
m = re.search(r"^STOP_IDS = \[([^\]]*)\]", open("gen.py").read(), re.M)
ids = [int(x) for x in m.group(1).split(",")]
assert sorted(ids) == sorted(eos_exp), ("gen.py STOP_IDS", ids, eos_exp)
assert "quantization_config" not in cfg, "unexpected quantization_config"
if samp_exp:
    for k, v in samp_exp.items():
        assert gc[k] == v, (k, gc.get(k), v)
from transformers import AutoTokenizer
tok = AutoTokenizer.from_pretrained(snap, local_files_only=True)
got = tok.convert_ids_to_tokens(sorted(eos_exp))
assert got == toks_exp, (got, toks_exp)
print("model guard ok", {"eos": sorted(eos_exp), "tokens": got, "torch_dtype": cfg.get("torch_dtype"), "sampling_checked": bool(samp_exp)})
