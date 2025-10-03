#!/bin/bash

echo "🔴 Stopping and removing all Docker containers..."
docker rm -f $(docker ps -aq) 2>/dev/null || echo "No containers to remove."

# Optional: remove all Docker volumes
echo "🗑️ Removing all Docker volumes..."
docker volume prune -f

echo "🚀 Exporting HLF_VERSION..."
export HLF_VERSION=1.4.6

echo "🚀 Starting Fabric network with docker-compose..."
docker-compose -f test/fixtures/docker-compose-2orgs-4peers-tls.yaml up --build
