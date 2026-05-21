#!/bin/bash
# play.sh - Automated execution for ECEDiTS Benchmarks

# Ensure we are in the script directory
cd "$(dirname "$0")"

echo "=========================================="
echo "   ECEDiTS AUTOMATED BENCHMARK SUITE      "
echo "=========================================="

# 1. Check for Sudo (needed for fix_permissions.sh)
if [[ $EUID -ne 0 ]]; then
   echo "[Play] This script will request sudo to fix telemetry permissions."
fi

# 2. Fix Permissions
if [ -f "../fix_permissions.sh" ]; then
    echo "[Play] Running permission fixer..."
    sudo bash ../fix_permissions.sh
else
    echo "[Play] Error: fix_permissions.sh not found in parent directory."
    exit 1
fi

# 3. Setup Dependencies (Automated)
echo "[Play] Setting up environment and dependencies..."
# Create venv if missing
if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi

# Install requirements
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

# 4. Run Benchmarks
echo "[Play] Starting the suite..."
# Use the venv python directly to avoid path issues
.venv/bin/python3 run_all.py

echo "=========================================="
echo "   BENCHMARK RUN COMPLETED                "
echo "=========================================="
