#!/usr/bin/env python
"""
List all GNN training runs stored in history.

Usage:
    python list_runs.py
"""

import os
import json
from pathlib import Path
from datetime import datetime

def list_runs():
    """List all archived training runs."""
    
    history_dir = Path("history")
    if not history_dir.exists():
        print("❌ No history folder found")
        return
    
    # Get all run folders
    run_folders = sorted([d for d in history_dir.iterdir() if d.is_dir() and d.name.startswith("run_")])
    
    if not run_folders:
        print("❌ No archived runs found")
        return
    
    print(f"\n{'='*90}")
    print(f"ARCHIVED GNN TRAINING RUNS ({len(run_folders)} total)")
    print(f"{'='*90}\n")
    
    for i, run_folder in enumerate(run_folders, 1):
        run_name = run_folder.name
        
        # Try to read metadata
        metadata_file = run_folder / "metadata.json"
        if metadata_file.exists():
            with open(metadata_file, "r") as f:
                metadata = json.load(f)
                timestamp = metadata.get("timestamp", "unknown")
                description = metadata.get("description", "no description")
        else:
            timestamp = "unknown"
            description = "no description"
        
        # Check what files exist
        files_present = []
        for suffix in [".pt", ".pth", ".csv"]:
            if any(run_folder.glob(f"*{suffix}")):
                files_present.append(suffix[1:])
        
        # Parse timestamp from folder name if needed
        if timestamp == "unknown":
            try:
                timestamps_str = run_name.split("_")[1] + "_" + run_name.split("_")[2]
                timestamp = f"{timestamps_str[:4]}-{timestamps_str[4:6]}-{timestamps_str[6:8]} {timestamps_str[9:11]}:{timestamps_str[11:13]}:{timestamps_str[13:15]}"
            except:
                pass
        
        print(f"{i:2d}. {run_name}")
        print(f"    │")
        print(f"    ├─ Timestamp: {timestamp}")
        print(f"    ├─ Description: {description}")
        print(f"    ├─ Files: {', '.join(files_present)}")
        print(f"    └─ Path: history/{run_name}/")
        print()
    
    print(f"{'='*90}")
    print(f"To view details: python view_run.py <run_name>")
    print(f"To compare runs: python compare_runs.py <run_1> <run_2> ...")
    print(f"{'='*90}\n")

if __name__ == "__main__":
    list_runs()
