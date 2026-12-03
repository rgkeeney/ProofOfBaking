#!/bin/bash
#SBATCH --time 0-1:00:0
#SBATCH --mem 16g
#SBATCH --job-name=hf_model_scrape
#SBATCH --output=/dev/null
#SBATCH --error=/dev/null

# Redirect stdout and stderr to a date-stamped file
LOG_FILE="run_logs/hf_model_scrape-$(date +%Y-%m-%d_%H).out"
exec > "$LOG_FILE" 2>&1


module load conda/latest

conda activate hf-data-scrape
set -e


echo "starting scrape of models"
python -u hf_sample.py  --filters uncensored abliterated