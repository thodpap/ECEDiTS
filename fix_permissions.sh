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
# Exclude all node_modules and .git directories from bulk chmod to preserve binary execution bits
# Use 'X' to only set executable bit on directories or files that already have it
find . \( -name "node_modules" -o -name ".git" \) -prune -o -type d -exec chmod 775 {} +
# Only apply 664 to files that are NOT already executable to avoid breaking binaries/scripts
find . \( -name "node_modules" -o -name ".git" \) -prune -o -type f -not -name "*.sh" -not -name "*.py" -not -perm /111 -exec chmod 664 {} +

# Ensure scripts remain executable
find . -name "*.sh" -o -name "run_all.py" -exec chmod +x {} +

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

# 4. CPU Power Monitoring Permissions (RAPL)
echo "⚡ Enabling CPU power monitoring access (Intel/AMD RAPL)..."
# RAPL counters often require root to read. We attempt to grant read access.
if [ -d "/sys/class/powercap" ]; then
    # Some systems use symlinks in /sys/class/powercap. 
    # We use a combination of globbing and find to ensure we hit all energy_uj files.
    sudo chmod 444 /sys/class/powercap/*/energy_uj 2>/dev/null
    sudo chmod 444 /sys/class/powercap/*/*/energy_uj 2>/dev/null
    # Also try the direct path in case symlinks are tricky
    if [ -d "/sys/devices/virtual/powercap" ]; then
        sudo find /sys/devices/virtual/powercap -name "energy_uj" -exec chmod 444 {} + 2>/dev/null
    fi
    echo "✅ Granted read access to available RAPL energy counters."
else
    echo "⚠️  Powercap directory not found. CPU power monitoring might not be available."
fi

echo "✨ Permissions fixed! The ECEDiTS ecosystem should now run smoothly."
