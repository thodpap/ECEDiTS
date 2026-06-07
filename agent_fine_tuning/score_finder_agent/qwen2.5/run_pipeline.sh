#!/bin/bash
set -e

# Go to the directory of this script
cd "$(dirname "$0")"

echo "📊 Step 1: Compiling local dataset and merging with synthetic data..."
../../../.venv/bin/python prepare_dataset.py

echo "🏎️ Step 2: Starting Unsloth training..."
../../../.venv/bin/python train.py

echo "📦 Step 3: Registering and uploading to Ollama..."
chmod +x import_to_ollama.sh
./import_to_ollama.sh

echo "🎉 Pipeline Completed Successfully!"
