#!/usr/bin/env bash
set -euo pipefail

# Run each setup script within its own directory to ensure relative paths are resolved correctly

echo "🛑 Cleaning up any lingering Blockchain/Fabric containers to save memory..."
docker rm -f orderer.example.com peer0.org1.example.com peer1.org1.example.com peer0.org2.example.com peer1.org2.example.com cli 2>/dev/null || echo "ℹ️ No blockchain containers found to remove."

echo "🚀 Initializing Network..."
bash ./setup_network.sh

# Blockchain Network Startup Removed (Bypassed)
# echo "🚀 Starting Blockchain Network..."
# (cd ./blockchain_network_setup && bash ./network.sh up)

echo "🚀 Starting Global Orchestrator..."
(cd ./global_orchestrator_setup && bash ./orchestrator.sh up)

echo "🚀 Starting GPU Cluster..."
(cd ./gpu_cluster_setup && bash ./gpu_cluster.sh up)

echo "🚀 Starting CPU Cluster..."
(cd ./cpu_cluster_setup && bash ./cpu_cluster.sh up)

echo "✅ All startup scripts completed successfully (Blockchain Bypassed)."