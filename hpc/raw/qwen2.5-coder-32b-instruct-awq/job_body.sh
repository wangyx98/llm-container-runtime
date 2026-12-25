#!/bin/bash
set -eo pipefail
umask 077
cd "$HOME/ctrb/c0_qwen32b_awq"

module load python/3.12.12vllm
export HF_HOME="$HOME/hf" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export VLLM_DISABLE_CUSTOM_ALL_REDUCE=1 VLLM_WORKER_MULTIPROC_METHOD=spawn
export VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1
export VLLM_USE_V1=0 VLLM_ATTENTION_BACKEND=XFORMERS

MODEL="$HOME/hf/hub/models--Qwen--Qwen2.5-Coder-32B-Instruct-AWQ/snapshots/1ed0a6145da0ce550c628e8e8b678f51e695995d"
[ -d "$MODEL" ] || { echo "ERROR: model dir missing: $MODEL"; exit 2; }

echo "=== environment ==="
date; hostname
module list 2>&1 || true
export PATH="$PATH:/usr/bin:/usr/local/bin:/cm/local/apps/cuda/libs/current/bin"
NVSMI="$(command -v nvidia-smi || true)"
if [ -n "$NVSMI" ]; then "$NVSMI" || true; else echo "nvidia-smi not found on this node"; fi
V="$(head -n 1 /proc/driver/nvidia/version 2>/dev/null || true)"
DRV=""; if [[ "$V" =~ ([0-9]{3})\.[0-9]+\.[0-9]+ ]]; then DRV="${BASH_REMATCH[1]}"; fi
echo "driver: $V (major=${DRV:-unknown})"
if [ -z "$DRV" ] || [ "$DRV" -lt 525 ]; then echo "ERROR: driver missing or older than 525"; exit 3; fi
NGPU=0; if [ -n "$NVSMI" ]; then NGPU="$("$NVSMI" -L 2>/dev/null | grep -c "^GPU" || true)"; fi
echo "visible GPUs: $NGPU"
if [ "$NGPU" -lt 2 ]; then echo "ERROR: only $NGPU GPU(s) visible; tensor parallel 2 needs 2"; exit 5; fi
python3 check_model.py "$MODEL"
du -shL "$MODEL"

echo "=== generation: 32B-AWQ, runs 1 2 3, chunk 32, max-model-len 10240 ==="
date
GEN_CONFIG_NAME="B" python3 -u gen.py --model-dir "$MODEL" --prompts prompts_C0.jsonl \
    --outdir out --runs 1 2 3 --chunk 32 --max-model-len 10240 --enforce-eager \
    --temperature 0.7 --top-p 0.8 --top-k 20 --repetition-penalty 1.05

wc -l out/run1.jsonl out/run2.jsonl out/run3.jsonl
for k in 1 2 3; do
  [ "$(wc -l < out/run$k.jsonl)" -eq 205 ] || { echo "ERROR: run$k is incomplete"; exit 6; }
done
touch out/FINISHED
date
