#!/usr/bin/env python3
import os
import sys
import shutil
import subprocess
import json
from pathlib import Path
import numpy as np
import pandas as pd

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent
DEST_DIR = PROJECT_ROOT / "thesis_construction" / "watt_prediction_results"
DEST_MODELS_DIR = DEST_DIR / "models"

# Ensure target directories exist
DEST_DIR.mkdir(parents=True, exist_ok=True)
DEST_MODELS_DIR.mkdir(parents=True, exist_ok=True)

def calculate_metrics(y_true, y_pred):
    err = y_pred - y_true
    abs_err = np.abs(err)
    
    mae = float(np.mean(abs_err))
    med_ae = float(np.median(abs_err))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    
    mean_true = float(np.mean(y_true))
    nrmse = float(rmse / mean_true) if mean_true > 0 else float('nan')
    mbe = float(np.mean(err))
    
    ss_res = float(np.sum(err ** 2))
    ss_tot = float(np.sum((y_true - mean_true) ** 2))
    r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else float('nan')
    
    denom = np.where(y_true == 0, np.nan, y_true)
    mape = float(np.nanmean(abs_err / denom) * 100.0)
    
    sum_true = float(np.sum(y_true))
    wmape = float(np.sum(abs_err) / sum_true * 100.0) if sum_true > 0 else float('nan')
    
    max_err = float(np.max(abs_err))
    
    return {
        "MAE": mae,
        "MedAE": med_ae,
        "RMSE": rmse,
        "NRMSE": nrmse,
        "MBE": mbe,
        "R2": r2,
        "MAPE_%": mape,
        "WMAPE_%": wmape,
        "Max_Error": max_err
    }

tasks = [
    {
        "name": "Mean Baseline",
        "dir": "mean_baseline_approach",
        "script": "mean_baseline_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--output_json"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": [],
        "filename_prefix": "mean_baseline"
    },
    # --- MLP Architecture a ---
    {
        "name": "MLP Arch A (n=256)",
        "dir": "mlp_approach",
        "script": "mlp_power_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--epochs", "50", "--patience", "3", "--arch", "a", "--hidden", "256", "--batch_size", "4096", "--device", "cuda"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": [],
        "filename_prefix": "mlp_arch_a_256"
    },
    {
        "name": "MLP Arch A (n=512)",
        "dir": "mlp_approach",
        "script": "mlp_power_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--epochs", "50", "--patience", "3", "--arch", "a", "--hidden", "512", "--batch_size", "4096", "--device", "cuda"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": [],
        "filename_prefix": "mlp_arch_a_512"
    },
    {
        "name": "MLP Arch A (n=1024)",
        "dir": "mlp_approach",
        "script": "mlp_power_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--epochs", "50", "--patience", "3", "--arch", "a", "--hidden", "1024", "--batch_size", "4096", "--device", "cuda"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": [],
        "filename_prefix": "mlp_arch_a_1024"
    },
    {
        "name": "MLP Arch A (n=2048)",
        "dir": "mlp_approach",
        "script": "mlp_power_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--epochs", "50", "--patience", "3", "--arch", "a", "--hidden", "2048", "--batch_size", "4096", "--device", "cuda"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": [],
        "filename_prefix": "mlp_arch_a_2048"
    },
    # --- MLP Architecture b ---
    {
        "name": "MLP Arch B (n=256)",
        "dir": "mlp_approach",
        "script": "mlp_power_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--epochs", "50", "--patience", "3", "--arch", "b", "--hidden", "256", "--batch_size", "4096", "--device", "cuda"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": [],
        "filename_prefix": "mlp_arch_b_256"
    },
    {
        "name": "MLP Arch B (n=512)",
        "dir": "mlp_approach",
        "script": "mlp_power_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--epochs", "50", "--patience", "3", "--arch", "b", "--hidden", "512", "--batch_size", "4096", "--device", "cuda"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": [],
        "filename_prefix": "mlp_arch_b_512"
    },
    {
        "name": "MLP Arch B (n=1024)",
        "dir": "mlp_approach",
        "script": "mlp_power_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--epochs", "50", "--patience", "3", "--arch", "b", "--hidden", "1024", "--batch_size", "4096", "--device", "cuda"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": ["best_mlp.pt", "mlp_power_predictor.pth"],
        "filename_prefix": "mlp_arch_b_1024"
    },
    {
        "name": "MLP Arch B (n=2048)",
        "dir": "mlp_approach",
        "script": "mlp_power_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--epochs", "50", "--patience", "3", "--arch", "b", "--hidden", "2048", "--batch_size", "4096", "--device", "cuda"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": [],
        "filename_prefix": "mlp_arch_b_2048"
    },
    # --- System MLP ---
    {
        "name": "System MLP (3 inputs)",
        "dir": "mlp_for_system",
        "script": "mlp_system_prediction.py",
        "args": ["--epochs", "50", "--patience", "3", "--batch_size", "4096", "--device", "cuda", "--target_scaling"],
        "csv_out": "future_predictions_with_errors_system.csv",
        "model_files": ["system_mlp_model.pt"],
        "filename_prefix": "system_mlp"
    },
    # --- LightGBM ---
    {
        "name": "LightGBM (n=300, leaves=255)",
        "dir": "lightgbm_approach",
        "script": "lightgbm_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--n_estimators", "300", "--max_depth", "10", "--num_leaves", "255", "--learning_rate", "0.02"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": [],
        "filename_prefix": "lgbm_300"
    },
    {
        "name": "LightGBM (n=600, leaves=511)",
        "dir": "lightgbm_approach",
        "script": "lightgbm_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--n_estimators", "600", "--max_depth", "15", "--num_leaves", "511", "--learning_rate", "0.02"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": ["lgbm_model.joblib"],
        "filename_prefix": "lightgbm"
    },
    # --- Random Forest ---
    {
        "name": "Random Forest (n=100, depth=20)",
        "dir": "random_forest_approach",
        "script": "random_forest_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--n_estimators", "100", "--max_depth", "20", "--min_samples_split", "20", "--min_samples_leaf", "8"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": [],
        "filename_prefix": "rf_100"
    },
    {
        "name": "Random Forest (n=300, depth=35)",
        "dir": "random_forest_approach",
        "script": "random_forest_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--n_estimators", "300", "--max_depth", "35", "--min_samples_split", "15", "--min_samples_leaf", "6"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": ["rf_model.joblib"],
        "filename_prefix": "random_forest"
    },
    # --- 1D CNN ---
    {
        "name": "1D CNN (lr=1e-4, patience=3)",
        "dir": "cnn_approach",
        "script": "cnn_power_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--epochs", "50", "--patience", "3", "--batch_size", "2048", "--learning_rate", "1e-4", "--device", "cuda"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": [],
        "filename_prefix": "cnn_1e4"
    },
    {
        "name": "1D CNN (lr=1e-3, patience=6)",
        "dir": "cnn_approach",
        "script": "cnn_power_prediction.py",
        "args": ["--csv", "../datasets/job_table.csv", "--target_scaling", "--epochs", "80", "--patience", "6", "--batch_size", "2048", "--learning_rate", "1e-3", "--device", "cuda"],
        "csv_out": "future_predictions_with_errors_job_table.csv",
        "model_files": ["best_cnn.pt", "cnn_power_predictor.pth"],
        "filename_prefix": "cnn"
    }
]

summary_results = {}

for task in tasks:
    name = task["name"]
    task_dir = SCRIPT_DIR / task["dir"]
    script_path = task_dir / task["script"]
    
    print("\n" + "=" * 80)
    print(f"▶ Running {name} ({task['script']}) ...")
    print("=" * 80)
    
    cmd = [sys.executable, str(script_path)] + task["args"]
    print(f"Command: {' '.join(cmd)}")
    print(f"CWD: {task_dir}")
    
    # Run the model script
    process = subprocess.Popen(
        cmd,
        cwd=str(task_dir),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1
    )
    
    # Stream output to terminal
    for line in process.stdout:
        print(line, end="")
    
    process.wait()
    
    if process.returncode != 0:
        print(f"❌ Error: {name} failed with exit code {process.returncode}")
        continue
    
    print(f"✅ {name} execution completed successfully.")
    
    # Process prediction output CSV
    csv_src_path = task_dir / task["csv_out"]
    if csv_src_path.exists():
        print(f"▶ Loading predictions from {csv_src_path} and calculating metrics...")
        df = pd.read_csv(csv_src_path)
        
        # Calculate consistent set of metrics
        metrics = calculate_metrics(df["y_true"].values, df["y_pred"].values)
        summary_results[name] = metrics
        
        print(f"Metrics computed for {name}:")
        for k, v in metrics.items():
            print(f"  {k:>12}: {v:,.3f}")
            
        # Copy prediction CSV to destination
        csv_dest_path = DEST_DIR / f"{task['filename_prefix']}_predictions.csv"
        shutil.copy2(csv_src_path, csv_dest_path)
        print(f"💾 Copied predictions CSV to {csv_dest_path}")
    else:
        print(f"⚠️ Warning: Could not find output CSV {csv_src_path}")
        
    # Copy model weight/joblib files to destination
    for f in task["model_files"]:
        f_src_path = task_dir / f
        if f_src_path.exists():
            f_dest_path = DEST_MODELS_DIR / f"{task['filename_prefix']}_{f}"
            shutil.copy2(f_src_path, f_dest_path)
            print(f"💾 Saved model file {f_src_path.name} -> {f_dest_path}")
        else:
            print(f"⚠️ Warning: Model file {f_src_path} not found")

# Save summary metrics to JSON
json_summary_path = DEST_DIR / "summary.json"
with open(json_summary_path, "w", encoding="utf-8") as f:
    json.dump(summary_results, f, indent=2)
print(f"\n💾 Saved summary JSON -> {json_summary_path}")

# Build Markdown summary report
md_lines = [
    "# Datacenter Power Prediction Workload Benchmarking",
    "",
    "This folder contains the results of rerunning the machine learning and deep learning prediction models on the PM100 dataset. All predictions are generated on the **future test split** (newest 20% of jobs).",
    "",
    "## Consolidated Model Comparison",
    "",
    "| Model | MAE (W) | MedAE (W) | RMSE (W) | NRMSE | MBE (W) | R² | MAPE (%) | WMAPE (%) | Max Error (W) |",
    "| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |"
]

model_order = [
    "Mean Baseline",
    "System MLP (3 inputs)",
    "MLP Arch A (n=256)",
    "MLP Arch A (n=512)",
    "MLP Arch A (n=1024)",
    "MLP Arch A (n=2048)",
    "MLP Arch B (n=256)",
    "MLP Arch B (n=512)",
    "MLP Arch B (n=1024)",
    "MLP Arch B (n=2048)",
    "LightGBM (n=300, leaves=255)",
    "LightGBM (n=600, leaves=511)",
    "Random Forest (n=100, depth=20)",
    "Random Forest (n=300, depth=35)",
    "1D CNN (lr=1e-4, patience=3)",
    "1D CNN (lr=1e-3, patience=6)"
]

for name in model_order:
    if name in summary_results:
        m = summary_results[name]
        md_lines.append(
            f"| **{name}** "
            f"| {m['MAE']:,.2f} "
            f"| {m['MedAE']:,.2f} "
            f"| {m['RMSE']:,.2f} "
            f"| {m['NRMSE']:.4f} "
            f"| {m['MBE']:+,.2f} "
            f"| {m['R2']:.4f} "
            f"| {m['MAPE_%']:.2f}% "
            f"| {m['WMAPE_%']:.2f}% "
            f"| {m['Max_Error']:,.2f} |"
        )

md_lines.extend([
    "",
    "### Metrics Glossary",
    "*   **MAE (Mean Absolute Error)**: Average magnitude of the errors.",
    "*   **MedAE (Median Absolute Error)**: Median of the errors (robust to skewed outliers).",
    "*   **RMSE (Root Mean Squared Error)**: Standard metric penalizing larger errors.",
    "*   **NRMSE (Normalized RMSE)**: RMSE normalized by the mean of the actual power (gives a relative performance scale).",
    "*   **MBE (Mean Bias Error)**: Directional bias. A positive value means systematic overprediction, negative means underprediction.",
    "*   **R² (Coefficient of Determination)**: Proportion of variance explained by features.",
    "*   **MAPE (Mean Absolute Percentage Error)**: Average percentage error (susceptible to distortion near 0 W).",
    "*   **WMAPE (Weighted MAPE)**: Weighted percentage error (more robust on skewed datasets).",
    "*   **Max Error**: Worst-case prediction discrepancy (critical for power capacity safety boundaries).",
    "",
    "## Organized Outputs",
    "*   **Predictions CSVs**: Saved in [watt_prediction_results](file:///home/nikosthedev/Desktop/ECEDiTS/thesis_construction/watt_prediction_results).",
    "*   **Model Weights/Dumps**: Saved in [models/](file:///home/nikosthedev/Desktop/ECEDiTS/thesis_construction/watt_prediction_results/models)."
])

md_summary_path = DEST_DIR / "summary.md"
md_summary_path.write_text("\n".join(md_lines), encoding="utf-8")
print(f"💾 Saved summary markdown -> {md_summary_path}")

print("\n" + "=" * 80)
print("🎉 ALL PREDICTIONS RERUN, ORGANIZED, AND SUMMARIZED SUCCESSFULLY!")
print("=" * 80)
