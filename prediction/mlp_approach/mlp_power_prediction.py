"""
Train a *simple* power‑prediction model using a **vanilla MLP** (no GNN
or PyTorch‑Geometric dependencies) for the workload traces from
*“Power‑Aware Scheduling for Multi‑Center HPC Electricity Cost
Optimisation.”*

Key points vs. the full GNN script
----------------------------------
1. **Tabular pipeline only** – each job is treated as an independent row;
   no graphs are built and `torch_geometric` is *not* required.
2. **Same data treatment** – we reuse `parse_dataset` so all one‑hot
   encoding, scaling and time‑ordered splits stay identical to the
   paper‑reproduction code.
3. **Compact training loop** – standard `DataLoader` + `MSELoss` with an
   optional early‑stopping patience.
4. **Inference helper** – `predict_power()` mirrors the GNN version but
   skips any graph construction.

Usage
-----

python mlp_power_prediction.py \
    --csv ../datasets/job_table.csv --use_batchnorm
     

python inference.py --csv ../datasets/test_split.csv

python calc_avg_pct_error.py

Produces:
* **best_mlp.pt** – raw weights of the best validation epoch
* **mlp_power_predictor.pth** – bundle with weights + encoders for
  portable inference
"""

from __future__ import annotations

import argparse, json, math
from pathlib import Path
from typing import Dict, List
from datetime import datetime

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset
from torch.optim import Adam

# -----------------------------------------------------------------------------
# 1 – CLI
# -----------------------------------------------------------------------------
def str_to_bool(v):
    """Convert string to boolean."""
    if isinstance(v, bool):
        return v
    if v.lower() in ('yes', 'true', 't', 'y', '1'):
        return True
    elif v.lower() in ('no', 'false', 'f', 'n', '0'):
        return False
    else:
        raise argparse.ArgumentTypeError('Boolean value expected.')

parser = argparse.ArgumentParser()
parser.add_argument("--csv", required=True, help="CSV with job traces")
parser.add_argument("--hidden", type=int, default=2048, help="MLP hidden width")
parser.add_argument("--dropout", type=float, default=0.4, help="dropout prob (0 = off)")
parser.add_argument("--use_batchnorm", action="store_true", help="insert BatchNorm layers")
parser.add_argument("--epochs", type=int, default=1000)
parser.add_argument("--cut", type=float, default=0.1, help="Fraction of oldest jobs for train+val (e.g., 0.8 = oldest 80% for train+val, newest 20% for future test)")
parser.add_argument("--patience", type=int, default=5, help="early‑stopping patience (epochs)")
parser.add_argument("--batch_size", type=int, default=1024)
parser.add_argument("--learning_rate", type=float, default=1e-4)
parser.add_argument("--weight_decay", type=float, default=1e-20, help="L2 regularization")
parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
parser.add_argument("--validation_split", type=float, default=0.2, help="Validation split within train+val: newest (1-validation_split) fraction becomes validation")

args = parser.parse_args()

DEVICE = torch.device(args.device)

# -----------------------------------------------------------------------------
# 2 – Data loading & preprocessing (delegated to helper)
# -----------------------------------------------------------------------------
print(f"▶ Loading {args.csv}")
from dataset_transformation import parse_dataset, _reduce_power
from scipy import sparse
from constants import *  # NUMERIC_COLS, CATEGORICAL_COLS, TARGET_COL

raw_df = pd.read_csv(args.csv)
X_train, y_train, X_val, y_val, X_future, y_future, num_scaler, target_scaler, ohe, ohe_cols, feature_cols, train_df, val_df, future_test_df = (
    parse_dataset(raw_df, args)
)

# After parse_dataset()
future_test_df.to_csv("../datasets/test_split.csv", index=False)
print("✅ Saved test split to datasets/test_split.csv")


print(f"Numeric scaler: mean → {num_scaler.mean_.round(2).tolist()} | scale → {num_scaler.scale_.round(2).tolist()}")
print(f"Target scaler:  mean={target_scaler.mean_[0]:.2f} W  scale={target_scaler.scale_[0]:.2f} W")


# -----------------------------------------------------------------------------
# 3 – Dataset & DataLoaders
# -----------------------------------------------------------------------------
class JobDataset(Dataset):
    def __init__(self, X_sparse, y_array):
        self.X = X_sparse
        self.y = y_array

    def __len__(self):
        return self.X.shape[0]

    def __getitem__(self, idx):
        # Get sparse row and convert to dense tensor
        x_dense = torch.tensor(self.X[idx].toarray().squeeze(), dtype=torch.float32)
        y_tensor = torch.tensor(self.y[idx], dtype=torch.float32).unsqueeze(0)
        return x_dense, y_tensor

train_loader = DataLoader(JobDataset(X_train, y_train), batch_size=args.batch_size, shuffle=False)
val_loader   = DataLoader(JobDataset(X_val, y_val),     batch_size=args.batch_size, shuffle=False)


# -----------------------------------------------------------------------------
# 4 – Model definition (re‑use existing PowerMLP)
# -----------------------------------------------------------------------------
from power_mlp import PowerMLP

model = PowerMLP(len(feature_cols), hidden=args.hidden, dropout=args.dropout,
                 use_batchnorm=args.use_batchnorm).to(DEVICE)

criterion = nn.MSELoss()
optimizer = Adam(model.parameters(), lr=args.learning_rate, weight_decay=args.weight_decay)

# -----------------------------------------------------------------------------
# 5 – Training loop with optional early stopping
# -----------------------------------------------------------------------------
print("▶ Training …")
patience_ctr, best_val = 0, float("inf")

for epoch in range(1, args.epochs + 1):
    # ---- train ----
    model.train()
    running_se, running_n = 0.0, 0
    for x, y in train_loader:
        x, y = x.to(DEVICE), y.to(DEVICE)
        optimizer.zero_grad()
        pred = model(x)
        loss = criterion(pred, y)
        loss.backward()
        optimizer.step()
        running_se += loss.item() * x.size(0)
        running_n  += x.size(0)

    rmse_tr = math.sqrt(running_se / running_n) * target_scaler.scale_[0]

    # ---- validation ----
    model.eval()
    val_se, val_n = 0.0, 0
    with torch.no_grad():
        for x, y in val_loader:
            x, y = x.to(DEVICE), y.to(DEVICE)
            pred = model(x)
            val_se += criterion(pred, y).item() * x.size(0)
            val_n  += x.size(0)

    rmse_val = math.sqrt(val_se / val_n) * target_scaler.scale_[0]
    print(f"Epoch {epoch:03d}   RMSE_train={rmse_tr:8.3f} W   RMSE_val={rmse_val:8.3f} W")

    # ---- early stopping ----
    if rmse_val < best_val:
        best_val = rmse_val
        patience_ctr = 0
        torch.save(model.state_dict(), "best_mlp.pt")
    else:
        patience_ctr += 1
        if patience_ctr > args.patience:
            print("⏹️  Early stopping triggered.")
            break

# -----------------------------------------------------------------------------
# 6 – Bundle artefact for portable inference
# -----------------------------------------------------------------------------
print("∅ Saving artefact bundle …")

bundle = {
    "model_state_dict": torch.load("best_mlp.pt", map_location="cpu"),
    "feature_cols": feature_cols,
    "numeric_means": num_scaler.mean_.tolist(),
    "numeric_scales": num_scaler.scale_.tolist(),
    "ohe_columns": ohe_cols,
    "categorical_cols": CATEGORICAL_COLS,
    "target_mean": float(target_scaler.mean_[0]),
    "target_scale": float(target_scaler.scale_[0]),
    "model_type": "mlp",
    "hidden": args.hidden,
    "dropout": args.dropout,
    "use_batchnorm": args.use_batchnorm,
}

torch.save(bundle, "mlp_power_predictor.pth")
print("✅ Bundle saved → mlp_power_predictor.pth")
# ⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠
# 7 – Evaluate on future test set + generate results
# ⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠⁠

print("\n▶ Evaluating on future test set…")

# Helper functions for evaluation
def _load_bundle(path):
    b = torch.load(path, map_location=DEVICE)
    from power_mlp import PowerMLP
    mdl = PowerMLP(
        in_feats=len(b["feature_cols"]),
        hidden=b["hidden"],
        dropout=b["dropout"],
        use_batchnorm=b["use_batchnorm"],
    ).to(DEVICE)
    mdl.load_state_dict(b["model_state_dict"])
    mdl.eval()
    return b, mdl

def _reconstruct_transformers_from_bundle(bundle):
    from sklearn.preprocessing import StandardScaler
    
    num_scaler = StandardScaler(with_mean=False)
    num_scaler.mean_ = np.array([])
    num_scaler.scale_ = np.array(bundle["numeric_scales"])
    num_scaler.var_ = np.array(bundle["numeric_scales"]) ** 2
    num_scaler.n_features_in_ = len(bundle["numeric_scales"])
    
    target_scaler = StandardScaler()
    target_scaler.mean_ = np.array([bundle["target_mean"]])
    target_scaler.scale_ = np.array([bundle["target_scale"]])
    target_scaler.var_ = np.array([bundle["target_scale"]]) ** 2
    target_scaler.n_features_in_ = 1
    
    return num_scaler, target_scaler

def predict_batch_streaming(X, bundle, mdl, batch_size=512):
    from scipy import sparse
    
    n = X.shape[0]
    preds = np.empty(n, dtype=np.float32)

    for start in range(0, n, batch_size):
        end = min(start + batch_size, n)
        if sparse.isspmatrix_csr(X):
            X_batch = X[start:end]
            X_dense = X_batch.toarray()
        else:
            X_dense = X[start:end]

        xt = torch.tensor(X_dense, dtype=torch.float32, device=DEVICE)
        with torch.no_grad():
            pred_norm = mdl(xt).cpu().numpy().reshape(-1)
        preds[start:end] = pred_norm

    y_pred = preds * bundle["target_scale"] + bundle["target_mean"]
    return y_pred.astype(np.float32, copy=False)

def regression_metrics(y_true, y_pred):
    err = y_pred - y_true
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err**2)))
    ss_res = float(np.sum(err**2))
    ss_tot = float(np.sum((y_true - np.mean(y_true))**2))
    r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else float("nan")
    denom = np.where(y_true == 0, np.nan, y_true)
    mape = float(np.nanmean(np.abs(err / denom)) * 100.0)
    med_ae = float(np.median(np.abs(err)))
    return {"MAE": mae, "RMSE": rmse, "R2": r2, "MAPE_%": mape, "Median_AE": med_ae}

# Load bundle and model
bundle, mdl = _load_bundle("mlp_power_predictor.pth")

# Prefer using the persisted test split CSV produced by parse_dataset
test_csv_path = Path(__file__).resolve().parent.parent / "datasets" / "test_split.csv"
if test_csv_path.exists():
    print(f"∅ Loading persisted test split from {test_csv_path}")
    df_test = pd.read_csv(test_csv_path)
    # Clean & reduce raw power column like in dataset_transformation
    df_test[TARGET_RAW] = df_test[TARGET_RAW].apply(_reduce_power)
    df_test.dropna(subset=NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"], inplace=True)
    df_test[TARGET_COL] = df_test[TARGET_RAW]

    # Build features using fitted transformers from parse_dataset
    num = num_scaler.transform(df_test[NUMERIC_COLS]).astype(np.float32)
    num_sp = sparse.csr_matrix(num)
    cat_sp = ohe.transform(df_test[CATEGORICAL_COLS].astype(str))
    X_future_file = sparse.hstack([num_sp, cat_sp], format="csr")

    # Ground-truth (actual) targets
    y_future_actual = df_test[TARGET_COL].to_numpy(dtype=np.float32, copy=False).reshape(-1)

    # Make predictions on future test set (from file)
    y_pred = predict_batch_streaming(X_future_file, bundle, mdl, batch_size=args.batch_size)
else:
    # Fall back to in-memory split returned by parse_dataset
    print("∅ Persisted test split not found; using in-memory future split")
    y_future_actual = y_future * bundle["target_scale"] + bundle["target_mean"]
    y_pred = predict_batch_streaming(X_future, bundle, mdl, batch_size=args.batch_size)

# Calculate errors
err = y_pred - y_future_actual
abs_err = np.abs(err)
pct_error = np.where(y_future_actual != 0, (abs_err / y_future_actual) * 100.0, np.nan)

# Create results DataFrame
results_df = pd.DataFrame({
    "y_true": y_future_actual,
    "y_pred": y_pred,
    "error": err,
    "abs_error": abs_err,
    "pct_error": pct_error,
})

# Save predictions with errors
# Ensure history directory exists and save dataset-specific prediction CSV there
dataset_name = Path(args.csv).stem if args.csv else "unknown_dataset"
script_dir = Path(__file__).resolve().parent
pred_fname = script_dir / f"future_predictions_with_errors_{dataset_name}.csv"
results_df.to_csv(pred_fname, index=False)
print(f"✅ Saved predictions with errors → {pred_fname}")

# Calculate and display metrics
metrics = regression_metrics(y_future_actual, y_pred)
print("\n=== Overall Evaluation Metrics (Future Test Set) ===")
for k, v in metrics.items():
    print(f"{k:>12}: {v:,.3f}")

# Calculate percentage error statistics
avg_pct_error = results_df['pct_error'].mean()
median_pct_error = results_df['pct_error'].median()
std_pct_error = results_df['pct_error'].std()
min_pct_error = results_df['pct_error'].min()
max_pct_error = results_df['pct_error'].max()

print("\n=== Percentage Error Statistics ===")
print(f"Average Percentage Error: {avg_pct_error:.2f}%")
print(f"Median Percentage Error:  {median_pct_error:.2f}%")
print(f"Std Dev:                  {std_pct_error:.2f}%")
print(f"Min:                      {min_pct_error:.2f}%")
print(f"Max:                      {max_pct_error:.2f}%")

print("\n✅ Evaluation complete!")

# ----------------- Append run to per-dataset archive CSV -----------------
try:
    # epochs variable exists from the training loop; fall back to requested epochs
    try:
        epochs_trained = int(epoch)
    except NameError:
        epochs_trained = int(args.epochs)

    # Ensure history directory exists, then archive file inside it
    history_dir = script_dir / "history"
    history_dir.mkdir(parents=True, exist_ok=True)
    archive_fname = str(history_dir / f"archive_{dataset_name}.csv")

    # Compact model structure description based on PowerMLP layout
    model_structure = (
        f"Linear({len(feature_cols)}->{args.hidden})->" \
        f"{'BN->' if args.use_batchnorm else ''}ReLU->Drop({args.dropout})->" \
        f"Linear({args.hidden}->{args.hidden})->" \
        f"{'BN->' if args.use_batchnorm else ''}ReLU->Drop({args.dropout})->Linear({args.hidden}->1)"
    )

    row = {
        "timestamp_utc": datetime.utcnow().isoformat(),
        "dataset_csv": str(args.csv),
        "dataset_name": dataset_name,
        "hidden": args.hidden,
        "dropout": args.dropout,
        "use_batchnorm": bool(args.use_batchnorm),
        "epochs_requested": args.epochs,
        "epochs_trained": epochs_trained,
        "patience": args.patience,
        "batch_size": args.batch_size,
        "learning_rate": args.learning_rate,
        "weight_decay": args.weight_decay,
        "cut": args.cut,
        "validation_split": args.validation_split,
        "n_features": len(feature_cols),
        "n_train": len(train_df),
        "n_val": len(val_df),
        "n_future": len(future_test_df),
        "model_structure": model_structure,
        "avg_pct_error": float(avg_pct_error) if not np.isnan(avg_pct_error) else None,
        "median_pct_error": float(median_pct_error) if not np.isnan(median_pct_error) else None,
        "std_pct_error": float(std_pct_error) if not np.isnan(std_pct_error) else None,
        "min_pct_error": float(min_pct_error) if not np.isnan(min_pct_error) else None,
        "max_pct_error": float(max_pct_error) if not np.isnan(max_pct_error) else None,
        # regression metrics
        "MAE": float(metrics.get("MAE")) if metrics.get("MAE") is not None else None,
        "RMSE": float(metrics.get("RMSE")) if metrics.get("RMSE") is not None else None,
        "R2": float(metrics.get("R2")) if metrics.get("R2") is not None else None,
        "MAPE_%": float(metrics.get("MAPE_%")) if metrics.get("MAPE_%") is not None else None,
        "Median_AE": float(metrics.get("Median_AE")) if metrics.get("Median_AE") is not None else None,
    }

    import os
    import pandas as _pd

    df_row = _pd.DataFrame([row])
    if os.path.exists(archive_fname):
        df_row.to_csv(archive_fname, mode="a", index=False, header=False)
    else:
        df_row.to_csv(archive_fname, mode="w", index=False, header=True)

    print(f"✅ Appended run summary to {archive_fname}")
except Exception as _e:
    print(f"⚠️  Failed to append archive row: {_e}")