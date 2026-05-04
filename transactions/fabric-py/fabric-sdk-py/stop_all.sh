#!/usr/bin/env bash
set -euo pipefail

# Run each setup script within its own directory to ensure relative paths are resolved correctly

echo "🛑 Stopping CPU Cluster..."
(cd ./cpu_cluster_setup && bash ./cpu_cluster.sh down)

echo "🛑 Stopping GPU Cluster..."
(cd ./gpu_cluster_setup && bash ./gpu_cluster.sh down)

echo "🛑 Stopping Global Orchestrator..."
(cd ./global_orchestrator_setup && bash ./orchestrator.sh down)

echo "🛑 Stopping Blockchain Network..."
(cd ./blockchain_network_setup && bash ./network.sh down)

echo "✅ All components stopped successfully."
