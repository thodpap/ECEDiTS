#!/bin/bash
set -e

# ECEDiTS Local Orchestrator Startup
# Using CSV-based storage to avoid database permission issues.

echo "📂 Initializing CSV Storage..."
mkdir -p db_data
export DB_DIR=./db_data

# Start Ollama server in background
echo "Starting Ollama server..."
export OLLAMA_HOST=0.0.0.0:11434
ollama serve > /app/ollama.log 2>&1 &

# Wait for Ollama to be ready
echo "Waiting for Ollama to be ready..."
until curl -s http://localhost:11434/api/tags > /dev/null; do
    sleep 2
done

# Start Local Orchestrator brain in foreground (uvicorn is blocking)
# We pull the model in the background so the API starts immediately
echo "Starting Local Orchestrator brain..."
(
    echo "Ensuring model ${OLLAMA_MODEL:-nikosvolos2003/hardware-extractor-tuned-ministral:latest} is ready (background)..."
    ollama pull ${OLLAMA_MODEL:-nikosvolos2003/hardware-extractor-tuned-ministral:latest}
) &

python3 local_orchestrator.py
