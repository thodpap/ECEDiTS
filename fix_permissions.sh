#!/usr/bin/env bash
# ECEDiTS Permission Fixer Script
# This script ensures that all files and directories have the necessary permissions 
# for the simulation to run without "Permission Denied" errors, and adds the current 
# user to the docker group if needed.

echo "🔧 Fixing permissions for ECEDiTS workspace..."

# 1. Project Files Permissions
# Grant read/write/execute to the current user and read/write to the group for all files
# and directories in the workspace.
echo "📂 Adjusting file system permissions..."
# Exclude all node_modules directories from bulk chmod to preserve binary execution bits
find . -name "node_modules" -prune -o -type d -exec chmod 775 {} +
find . -name "node_modules" -prune -o -type f -exec chmod 664 {} +

# Ensure shell scripts remain executable
find . -name "*.sh" -exec chmod +x {} +

# 2. Docker Permissions
# Check if the current user is in the docker group.
if ! groups $USER | grep &>/dev/null "\bdocker\b"; then
    echo "🐳 Current user is not in the 'docker' group."
    echo "🔒 Attempting to add $USER to the docker group (requires sudo)..."
    sudo usermod -aG docker $USER
    echo "✅ User added to docker group. You may need to log out and back in for this to take effect."
    echo "💡 Tip: You can run 'newgrp docker' in your current terminal to apply it immediately."
else
    echo "✅ User is already in the docker group."
fi

# 3. Docker Socket Permissions
# Sometimes even if in the group, the socket has restrictive permissions.
if [ -e /var/run/docker.sock ]; then
    echo "🔌 Ensuring docker socket is accessible..."
    sudo chmod 666 /var/run/docker.sock
fi

echo "✨ Permissions fixed! The ECEDiTS ecosystem should now run smoothly."
