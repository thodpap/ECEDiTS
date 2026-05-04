#!/bin/bash
echo "🌐 Creating shared ECEDiTS Docker network..."
docker network create ecedits_network || echo "⚠️ Network already exists."
