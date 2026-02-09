#!/usr/bin/env python
"""
Compare metrics across multiple archived runs.

Usage:
    python compare_runs.py run_A run_B run_C
    python compare_runs.py run_20260208_* 
"""

import sys
import json
import glob
from pathlib import Path
import pandas as pd

def compare_runs(*run_names):
    """Compare test metrics across multiple runs."""
    
    if not run_names:
        print("Usage: python compare_runs.py <run_1> <run_2> ...")
        print("Example: python compare_runs.py run_20260208_143052_exp1 run_20260208_143212_exp2")
        return
    
    # Expand wildcards
    expanded_names = []
    for pattern in run_names:
        matches = glob.glob(f"history/{pattern}")
        if matches:
            expanded_names.extend([Path(m).name for m in matches])
        else:
            expanded_names.append(pattern)
    
    run_names = expanded_names
    
    print(f"\n{'='*100}")
    print(f"COMPARING {len(run_names)} RUNS")
    print(f"{'='*100}\n")
    
    results = []
    
    for run_name in run_names:
        run_folder = Path("history") / run_name
        
        if not run_folder.exists():
            print(f"⚠️  Run not found: {run_name}")
            continue
        
        result = {"run": run_name}
        
        # Get metadata
        metadata_file = run_folder / "metadata.json"
        if metadata_file.exists():
            try:
                with open(metadata_file, "r") as f:
                    metadata = json.load(f)
                result["description"] = metadata.get("description", "")
                result["timestamp"] = metadata.get("timestamp", "")[:10]  # Just date
            except:
                pass
        
        # Get test metrics
        test_metrics = run_folder / "test_metrics.json"
        if test_metrics.exists():
            try:
                with open(test_metrics, "r") as f:
                    metrics = json.load(f)
                result["rmse_w"] = metrics.get("rmse_w", float('nan'))
                result["mae_w"] = metrics.get("mae_w", float('nan'))
                result["mape_percent"] = metrics.get("mape_percent", float('nan'))
                result["r2"] = metrics.get("r2", float('nan'))
                result["test_samples"] = metrics.get("num_test_samples", 0)
            except:
                pass
        
        results.append(result)
    
    if not results:
        print("❌ No runs with metrics found")
        return
    
    # Create comparison DataFrame
    df = pd.DataFrame(results)
    
    # Display table
    print("Run Comparison:")
    print("-" * 100)
    
    # Core metrics columns
    metric_cols = ["rmse_w", "mae_w", "mape_percent", "r2"]
    
    # Print header
    print(f"{'Run Name':<45} | {'RMSE (W)':>11} | {'MAE (W)':>11} | {'MAPE (%)':>11} | {'R²':>8}")
    print("-" * 100)
    
    # Print rows with highlights
    for idx, row in df.iterrows():
        run_shortname = row["run"][-40:]  # Last 40 chars
        rmse = row.get("rmse_w", float('nan'))
        mae = row.get("mae_w", float('nan'))
        mape = row.get("mape_percent", float('nan'))
        r2 = row.get("r2", float('nan'))
        
        # Format values
        rmse_str = f"{rmse:.3f}" if pd.notna(rmse) else "N/A"
        mae_str = f"{mae:.3f}" if pd.notna(mae) else "N/A"
        mape_str = f"{mape:.2f}" if pd.notna(mape) else "N/A"
        r2_str = f"{r2:.4f}" if pd.notna(r2) else "N/A"
        
        print(f"{run_shortname:<45} | {rmse_str:>11} | {mae_str:>11} | {mape_str:>11} | {r2_str:>8}")
    
    print("-" * 100)
    
    # Summary statistics
    print("\nSummary Statistics:")
    for col in metric_cols:
        if col in df.columns:
            valid_vals = df[col].dropna()
            if len(valid_vals) > 0:
                unit = "W" if "w" in col else "%" if "percent" in col else ""
                print(f"  {col:15} | Min: {valid_vals.min():8.3f} {unit}  Avg: {valid_vals.mean():8.3f} {unit}  Max: {valid_vals.max():8.3f} {unit}")
    
    # Best performers
    print(f"\nBest Performers:")
    if "rmse_w" in df.columns:
        best_rmse = df.loc[df["rmse_w"].idxmin()]
        print(f"  🥇 Lowest RMSE: {best_rmse['run'][-40:]} ({best_rmse['rmse_w']:.3f} W)")
    if "r2" in df.columns:
        best_r2 = df.loc[df["r2"].idxmax()]
        print(f"  🥇 Highest R²: {best_r2['run'][-40:]} ({best_r2['r2']:.4f})")
    if "mape_percent" in df.columns:
        best_mape = df.loc[df["mape_percent"].idxmin()]
        print(f"  🥇 Lowest MAPE: {best_mape['run'][-40:]} ({best_mape['mape_percent']:.2f}%)")
    
    print(f"\n{'='*100}\n")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python compare_runs.py <run_1> <run_2> ...")
        print("Example: python compare_runs.py run_20260208_143052_exp1 run_20260208_143212_exp2")
        print("Example: python compare_runs.py 'run_20260208_*'  # Compare all from that date")
        sys.exit(1)
    
    compare_runs(*sys.argv[1:])
