#!/bin/bash

set -eo pipefail
umask 077
cd "$HOME/ctrb/c0_llama"

module load python/3.12.12vllm
export HF_HOME="$HOME/hf" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export VLLM_DISABLE_CUSTOM_ALL_REDUCE=1 VLLM_WORKER_MULTIPROC_METHOD=spawn
export VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1

MODEL="$HOME/hf/hub/models--meta-llama--Llama-3.1-8B-Instruct/snapshots/0e9e39f249a16976918f6564b8830bc894c89659"

echo "=== environment ==="
date; hostname
export PATH="$PATH:/usr/bin:/usr/local/bin:/cm/local/apps/cuda/libs/current/bin"
echo "PATH=$PATH"
module list 2>&1 || true
NVSMI="$(command -v nvidia-smi || true)"
if [ -n "$NVSMI" ]; then "$NVSMI" || true; else echo "nvidia-smi not found on this node"; fi
ls -l /dev/nvidia* 2>&1 | head -n 10 || true
cat /proc/driver/nvidia/version 2>&1 | head -n 3 || true
V="$(head -n 1 /proc/driver/nvidia/version 2>/dev/null || true)"
DRV=""; if [[ "$V" =~ ([0-9]{3})\.[0-9]+\.[0-9]+ ]]; then DRV="${BASH_REMATCH[1]}"; fi
echo "driver: $V (major=${DRV:-unknown})"
if [ -z "$DRV" ] || [ "$DRV" -lt 525 ]; then echo "ERROR: driver on $(hostname) is missing or older than 525 (needed for CUDA 12.4 torch)"; exit 3; fi
LDC="$(/sbin/ldconfig -p 2>/dev/null || true)"
if ! grep -q "libcuda.so.1" <<<"$LDC"; then echo "ERROR: libcuda.so.1 not visible on $(hostname)"; exit 4; fi
echo "CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-unset} SLURM_JOB_GPUS=${SLURM_JOB_GPUS:-unset} SLURM_GPUS_ON_NODE=${SLURM_GPUS_ON_NODE:-unset} SLURM_JOB_PARTITION=${SLURM_JOB_PARTITION:-unset}"
scontrol show job "$SLURM_JOB_ID" 2>&1 | tr " " "\n" | grep -E "^(TresPerNode|AllocTRES|TRES|Partition|NodeList)=" || true
NGPU=0; if [ -n "$NVSMI" ]; then NGPU="$("$NVSMI" -L 2>/dev/null | grep -c "^GPU" || true)"; fi
echo "visible GPUs: $NGPU"
if [ "$NGPU" -lt 2 ]; then echo "ERROR: only $NGPU GPU(s) visible on $(hostname); tensor parallel 2 needs 2"; exit 5; fi
python3 -c "import torch, vllm; print('torch', torch.__version__, 'cuda', torch.version.cuda, 'vllm', vllm.__version__); print('cuda available', torch.cuda.is_available(), 'gpus', torch.cuda.device_count())"

check_smoke () {
python3 - "$1" <<'PY'
import json, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
ok = len(rows) == 5 and all(len(r["raw_text"].strip()) > 20 for r in rows)
for r in rows[:2]:
    print("--- smoke sample", r["case_id"], r["finish_reason"], r["n_output_tokens"], "tokens ---")
    print(r["raw_text"][:500])
sys.exit(0 if ok else 1)
PY
}

CHOSEN=""
EXTRA=""
for CFG in B; do
  unset VLLM_ATTENTION_BACKEND || true
  EXTRA=""
  case "$CFG" in
    A) export VLLM_USE_V1=0; export VLLM_ATTENTION_BACKEND=XFORMERS ;;
    B) export VLLM_USE_V1=0; export VLLM_ATTENTION_BACKEND=XFORMERS; EXTRA="--enforce-eager" ;;
    C) export VLLM_USE_V1=1 ;;
  esac
  echo "=== smoke test, config $CFG ==="
  SM="smoke_${SLURM_JOB_ID}_${CFG}"
  if GEN_CONFIG_NAME="$CFG" python3 -u gen.py --model-dir "$MODEL" --prompts prompts_C0.jsonl \
        --outdir "$SM" --runs 1 --limit 5 $EXTRA && check_smoke "$SM/run1.jsonl"; then
    CHOSEN="$CFG"
    break
  fi
  echo "config $CFG failed"
done
[ -n "$CHOSEN" ] || { echo "no config passed the smoke test"; exit 1; }
echo "=== using config $CHOSEN ==="

GEN_CONFIG_NAME="$CHOSEN" python3 -u gen.py --model-dir "$MODEL" --prompts prompts_C0.jsonl \
    --outdir out --runs 1 2 3 $EXTRA

wc -l out/run1.jsonl out/run2.jsonl out/run3.jsonl
touch out/FINISHED
date
