#!/usr/bin/env python
"""
View detailed information from a specific archived run.

Usage:
    python view_run.py run_20260208_143052_my_experiment
"""

import sys
import json
import pandas as pd
from pathlib import Path

def view_run(run_name: str):
    """Display detailed information about a specific run."""
    
    run_folder = Path("history") / run_name
    
    if not run_folder.exists():
        print(f"❌ Run folder not found: {run_name}")
        print(f"   Use 'python list_runs.py' to see available runs")
        return
    
    print(f"\n{'='*80}")
    print(f"RUN DETAILS: {run_name}")
    print(f"{'='*80}\n")
    
    # Metadata
    metadata_file = run_folder / "metadata.json"
    if metadata_file.exists():
        with open(metadata_file, "r") as f:
            metadata = json.load(f)
        print("Metadata:")
        for key, value in metadata.items():
            print(f"  • {key}: {value}")
    
    # Training log
    training_log = run_folder / "training_log.txt"
    if training_log.exists():
        print(f"\nTraining Log (last 20 lines):")
        with open(training_log, "r") as f:
            lines = f.readlines()
        for line in lines[-20:]:
            print(f"  {line.rstrip()}")
    
    # Test metrics
    test_metrics = run_folder / "test_metrics.json"
    if test_metrics.exists():
        with open(test_metrics, "r") as f:
            metrics = json.load(f)
        print(f"\nTest Set Evaluation Metrics:")
        for key, value in metrics.items():
            if isinstance(value, float):
                if "percent" in key:
                    print(f"  • {key}: {value:.2f}%")
                elif "r2" in key:
                    print(f"  • {key}: {value:.4f}")
                else:
                    print(f"  • {key}: {value:.3f}")
            else:
                print(f"  • {key}: {value}")
    
    # Test predictions summary
    test_predictions = run_folder / "test_predictions.csv"
    if test_predictions.exists():
        df = pd.read_csv(test_predictions)
        print(f"\nTest Predictions Summary:")
        print(f"  • Total samples: {len(df)}")
        print(f"  • Mean predicted power: {df['predicted_power_w'].mean():.1f} W")
        print(f"  • Mean actual power: {df['actual_power_w'].mean():.1f} W")
        print(f"  • Mean error: {df['error_w'].mean():.1f} W")
        print(f"  • Mean absolute error: {df['abs_error_w'].mean():.1f} W")
        print(f"  • Mean percent error: {df['percent_error'].mean():.2f}%")
        
        print(f"\n  Top 5 best predictions (smallest error):")
        best = df.nsmallest(5, 'abs_error_w')[['predicted_power_w', 'actual_power_w', 'abs_error_w']]
        for idx, row in best.iterrows():
            print(f"    Pred: {row['predicted_power_w']:7.1f}W  Actual: {row['actual_power_w']:7.1f}W  Error: {row['abs_error_w']:6.1f}W")
        
        print(f"\n  Top 5 worst predictions (largest error):")
        worst = df.nlargest(5, 'abs_error_w')[['predicted_power_w', 'actual_power_w', 'abs_error_w']]
        for idx, row in worst.iterrows():
            print(f"    Pred: {row['predicted_power_w']:7.1f}W  Actual: {row['actual_power_w']:7.1f}W  Error: {row['abs_error_w']:6.1f}W")
    
    # Artifacts present
    print(f"\nArtifacts:")
    for file in sorted(run_folder.glob("*")):
        if file.is_file():
            size_kb = file.stat().st_size / 1024
            if size_kb > 1024:
                print(f"  ✓ {file.name:<30} ({size_kb/1024:.1f} MB)")
            else:
                print(f"  ✓ {file.name:<30} ({size_kb:.1f} KB)")
    
    print(f"\n{'='*80}\n")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python view_run.py <run_name>")
        print("Example: python view_run.py run_20260208_143052_my_experiment")
        sys.exit(1)
    
    run_name = sys.argv[1]
    view_run(run_name)
