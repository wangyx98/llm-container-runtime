#!/bin/bash
#SBATCH --job-name=c0-q32awq-smoke
#SBATCH --partition=gpu2
#SBATCH --gres=gpu:tesla:2
#SBATCH --cpus-per-task=3
#SBATCH --mem=48G
#SBATCH --time=01:30:00
#SBATCH --open-mode=append
#SBATCH --output=%x-%j.out

cd "$HOME/ctrb/c0_qwen32b_awq"
sha256sum gen.py job_smoke.sh prompts_C0.jsonl
exec bash "$HOME/ctrb/c0_qwen32b_awq/job_smoke.sh"
