#!/usr/bin/env bash
set -euo pipefail

# ECEDiTS Demo Frontend Launcher
# This script starts the Node.js Aggregator and the Next.js Dashboard concurrently.

echo "🎨 Starting ECEDiTS Demo Frontend..."

# Function to handle cleanup on exit
cleanup() {
    echo ""
    echo "🛑 Shutting down demo components..."
    # Kill all processes in this script's process group
    kill 0
}

trap cleanup EXIT

# 1. Start the Aggregator Server
echo "🚀 Starting Aggregator Service (Port 4000)..."
(cd server && node index.js) &

# 2. Build and Start the Next.js Client
echo "💻 Building and Starting Next.js Dashboard (Port 3001)..."
(cd client && npm run build && PORT=3001 npm run start) &

# 3. Wait a moment and then try to open the browser
(
  sleep 5
  echo ""
  echo "----------------------------------------------------------"
  echo "📊 DASHBOARD READY: http://localhost:3001"
  echo "----------------------------------------------------------"
  echo ""
  # Attempt to open browser based on OS
  if command -v xdg-open > /dev/null; then
    xdg-open http://localhost:3001
  elif command -v open > /dev/null; then
    open http://localhost:3001
  fi
) &

echo "✅ Demo frontend is initializing. Press Ctrl+C to stop everything."
wait
