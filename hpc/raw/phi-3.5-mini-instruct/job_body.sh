#!/bin/bash
set -eo pipefail
umask 077
cd "$HOME/ctrb/c0_phi35mini"

module load python/3.12.12vllm
export HF_HOME="$HOME/hf" HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export VLLM_DISABLE_CUSTOM_ALL_REDUCE=1 VLLM_WORKER_MULTIPROC_METHOD=spawn
export VLLM_NO_USAGE_STATS=1 DO_NOT_TRACK=1
export VLLM_USE_V1=0 VLLM_ATTENTION_BACKEND=XFORMERS

MODEL="/home/yuw0009/hf/hub/models--microsoft--Phi-3.5-mini-instruct/snapshots/2fe192450127e6a83f7441aef6e3ca586c338b77"

echo "=== environment ==="
date; hostname
export PATH="$PATH:/usr/bin:/usr/local/bin:/cm/local/apps/cuda/libs/current/bin"
module list 2>&1 || true
NVSMI="$(command -v nvidia-smi || true)"
if [ -n "$NVSMI" ]; then "$NVSMI" || true; else echo "nvidia-smi not found on this node"; fi
V="$(head -n 1 /proc/driver/nvidia/version 2>/dev/null || true)"
DRV=""; if [[ "$V" =~ ([0-9]{3})\.[0-9]+\.[0-9]+ ]]; then DRV="${BASH_REMATCH[1]}"; fi
echo "driver: $V (major=${DRV:-unknown})"
if [ -z "$DRV" ] || [ "$DRV" -lt 525 ]; then echo "ERROR: driver on $(hostname) is missing or older than 525"; exit 3; fi
LDC="$(/sbin/ldconfig -p 2>/dev/null || true)"
if ! grep -q "libcuda.so.1" <<<"$LDC"; then echo "ERROR: libcuda.so.1 not visible on $(hostname)"; exit 4; fi
echo "CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-unset} SLURM_JOB_PARTITION=${SLURM_JOB_PARTITION:-unset}"
NGPU=0; if [ -n "$NVSMI" ]; then NGPU="$("$NVSMI" -L 2>/dev/null | grep -c "^GPU" || true)"; fi
echo "visible GPUs: $NGPU"
if [ "$NGPU" -lt 2 ]; then echo "ERROR: only $NGPU GPU(s) visible on $(hostname)"; exit 5; fi
python3 -c "import torch, vllm; print('torch', torch.__version__, 'cuda', torch.version.cuda, 'vllm', vllm.__version__); print('cuda available', torch.cuda.is_available(), 'gpus', torch.cuda.device_count())"

python3 -u check_model.py "$MODEL" '[32000,32001,32007]' '["<|endoftext|>","<|assistant|>","<|end|>"]' 'null'

GEN_CONFIG_NAME=B python3 -u gen.py --model-dir "$MODEL" --prompts prompts_C0.jsonl \
    --outdir out --runs 1 2 3 --chunk 32 --enforce-eager --max-model-len 12288 --temperature 0.7 --top-p 0.9 --top-k=-1 --repetition-penalty 1.0

for k in 1 2 3; do
  n="$(wc -l < out/run$k.jsonl)"
  [ "$n" -eq 205 ] || { echo "ERROR: run$k has $n lines, expected 205"; exit 6; }
done
( cd out && sha256sum run1.jsonl run2.jsonl run3.jsonl > SHA256SUMS )
touch out/FINISHED
date
