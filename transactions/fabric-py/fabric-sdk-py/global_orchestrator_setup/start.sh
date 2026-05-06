#!/bin/bash
set -e

# ECEDiTS Global Orchestrator Startup
# Using CSV-based storage to avoid database permission issues.

echo "📂 Initializing CSV Storage..."
mkdir -p db_data
export DB_DIR=./db_data

mkdir -p workload_results

# Start gRPC server in the background
echo "Starting gRPC server..."
python3 server.py &

# Start FastAPI server in the foreground
echo "Starting FastAPI server..."
python3 api.py
