#!/bin/bash
#SBATCH --time 0-48:00:0
#SBATCH --mem 16g
#SBATCH --job-name=hf_post_scrape
#SBATCH --output=/dev/null
#SBATCH --error=/dev/null

# Redirect stdout and stderr to a date-stamped file
LOG_FILE="run_logs/hf_post_scrape-$(date +%Y-%m-%d_%H).out"
exec > "$LOG_FILE" 2>&1

module load conda/latest

conda activate hf-data-scrape
set -e

echo "starting scrape of models"
python -u hf_posts.py  -f hf_files/model_metadata/current-model_metadata_1796243611.csv -r 2500