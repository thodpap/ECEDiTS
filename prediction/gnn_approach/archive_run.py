#!/usr/bin/env python
"""
Archive current GNN training run to history folder with timestamp.

Usage:
    python archive_run.py "description of this run"

Creates:
    history/run_YYYYMMDD_HHMMSS_description/
    ├── config.json
    ├── training_log.txt
    ├── best_gnn.pt
    ├── gnn_power_predictor.pth
    └── test_predictions.csv
"""

import os
import sys
import json
import shutil
from datetime import datetime
from pathlib import Path

def archive_run(description: str = ""):
    """Archive current training artifacts to history folder."""
    
    # Get current directory
    current_dir = Path.cwd()
    history_dir = current_dir / "history"
    history_dir.mkdir(exist_ok=True)
    
    # Create timestamped folder name
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    desc_safe = description.replace(" ", "_").replace("/", "_")[:50] if description else "run"
    run_folder = history_dir / f"run_{timestamp}_{desc_safe}"
    run_folder.mkdir(exist_ok=True)
    
    print(f"\n▶ Archiving run to: {run_folder}")
    
    # Files to archive
    artifacts = {
        "best_gnn.pt": "Model weights",
        "gnn_power_predictor.pth": "Inference bundle",
        "test_predictions.csv": "Test predictions",
    }
    
    copied = 0
    for filename, desc in artifacts.items():
        src = current_dir / filename
        if src.exists():
            dst = run_folder / filename
            shutil.copy2(src, dst)
            print(f"  ✓ Copied {desc:<20} → {filename}")
            copied += 1
        else:
            print(f"  ✗ Missing {desc:<20} ({filename})")
    
    # Create metadata file
    metadata = {
        "description": description,
        "timestamp": datetime.now().isoformat(),
        "artifacts_copied": copied,
        "source_directory": str(current_dir),
    }
    metadata_file = run_folder / "metadata.json"
    with open(metadata_file, "w") as f:
        json.dump(metadata, f, indent=2)
    print(f"  ✓ Created metadata")
    
    print(f"\n✅ Run archived successfully!")
    print(f"   Location: {run_folder}")
    
    return run_folder

if __name__ == "__main__":
    description = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else ""
    archive_run(description)
