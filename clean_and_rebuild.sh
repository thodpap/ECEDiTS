#!/usr/bin/env bash
set -e

echo "🧹 Cleaning up old ECEDiTS database state and containers..."

# 1. Stop all containers
echo "🛑 Stopping containers..."
(cd transactions/fabric-py/fabric-sdk-py && bash stop_all.sh) || true

# 2. Delete old MySQL data directories to prevent permission conflicts
echo "🗑️ Deleting old database volumes..."
rm -rf transactions/fabric-py/fabric-sdk-py/global_orchestrator_setup/global_db_data
rm -rf transactions/fabric-py/fabric-sdk-py/cpu_cluster_setup/cpu_db_data
rm -rf transactions/fabric-py/fabric-sdk-py/gpu_cluster_setup/gpu_db_data

# 3. Create fresh CSV directories
mkdir -p transactions/fabric-py/fabric-sdk-py/global_orchestrator_setup/global_db_data
mkdir -p transactions/fabric-py/fabric-sdk-py/cpu_cluster_setup/cpu_db_data
mkdir -p transactions/fabric-py/fabric-sdk-py/gpu_cluster_setup/gpu_db_data

# 4. Rebuild images to ensure MySQL is completely removed
echo "🛠️ Rebuilding ECEDiTS images (this may take a few minutes)..."
(cd transactions/fabric-py/fabric-sdk-py/global_orchestrator_setup && docker compose build --no-cache)
(cd transactions/fabric-py/fabric-sdk-py/cpu_cluster_setup && docker compose build --no-cache)
(cd transactions/fabric-py/fabric-sdk-py/gpu_cluster_setup && docker compose build --no-cache)

# 5. Update Frontend dependencies
echo "📦 Updating Frontend dependencies..."
(cd demo_frontend/server && npm install)

echo "✅ System cleaned and rebuilt with CSV storage. You can now run startup_all.sh."
