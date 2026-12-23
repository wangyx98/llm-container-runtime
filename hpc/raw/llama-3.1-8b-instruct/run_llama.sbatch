#!/bin/bash
#SBATCH --job-name=c0-llama
#SBATCH --partition=gpu2
#SBATCH --gres=gpu:tesla:2
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=05:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH --output=%x-%j.out

cd "$HOME/ctrb/c0_llama"
sha256sum gen.py job_body.sh prompts_C0.jsonl
exec bash "$HOME/ctrb/c0_llama/job_body.sh"
