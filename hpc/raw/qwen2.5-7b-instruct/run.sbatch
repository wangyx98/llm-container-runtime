#!/bin/bash
#SBATCH --job-name=c0-q7inst
#SBATCH --partition=gpu2
#SBATCH --gres=gpu:tesla:2
#SBATCH --cpus-per-task=3
#SBATCH --mem=48G
#SBATCH --time=04:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH --output=%x-%j.out

cd "$HOME/ctrb/c0_qwen7b_inst"
sha256sum gen.py job_body.sh prompts_C0.jsonl check_model.py
exec bash "$HOME/ctrb/c0_qwen7b_inst/job_body.sh"
