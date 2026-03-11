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
    --csv ../datasets/job_table.csv --target_scaling
     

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
import matplotlib.pyplot as plt

# -----------------------------------------------------------------------------
# 1 – CLI
# -----------------------------------------------------------------------------


parser = argparse.ArgumentParser()
parser.add_argument("--csv", required=True, help="CSV with job traces")
parser.add_argument("--hidden", type=int, default=256,help="MLP hidden width")
parser.add_argument("--dropout", type=float, default=0, help="dropout prob (0 = off)")
parser.add_argument("--use_batchnorm", action="store_true", help="insert BatchNorm layers")
parser.add_argument("--epochs", type=int, default=1000)
parser.add_argument("--cut", type=float, default=0.8, help="Fraction of oldest jobs for train+val (e.g., 0.8 = oldest 80%% for train+val, newest 20%% for future test)")
parser.add_argument("--patience", type=int, default=5, help="early‑stopping patience (epochs)")
parser.add_argument("--batch_size", type=int, default=1024)
parser.add_argument("--learning_rate", type=float, default=1e-4)
parser.add_argument("--weight_decay", type=float, default=0, help="L2 regularization")
parser.add_argument("--loss", choices=["mse", "l1", "huber", "smoothl1", "logcosh", "quantile", "weighted", "mine"], default="l1", help="Loss function: mse, l1, huber, smoothl1, logcosh, quantile, weighted, mine (custom)")
parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
parser.add_argument("--validation_split", type=float, default=0.1, help="Validation split within train+val: newest (1-validation_split) fraction becomes validation")
parser.add_argument("--target_scaling", action="store_true", help="Enable StandardScaler on target (power). Off by default so MineLoss thresholds work in real watts.")

args = parser.parse_args()

DEVICE = torch.device(args.device)

# -----------------------------------------------------------------------------
# 2 – Data loading & preprocessing (delegated to helper)
# -----------------------------------------------------------------------------
print(f"▶ Loading {args.csv}")
from dataset_transformation import parse_dataset, _reduce_power
from scipy import sparse
from constants import *  # NUMERIC_COLS, TARGET_COL
USE_NODES_CATEGORICAL = "nodes" in CATEGORICAL_COLS

raw_df = pd.read_csv(args.csv)
X_train, y_train, X_val, y_val, X_future, y_future, num_scaler, target_scaler, ohe, ohe_cols, feature_cols, train_df, val_df, future_test_df, known_users, known_hours, known_days, known_nodes = (
    parse_dataset(raw_df, args)
)

# After parse_dataset()
future_test_df.to_csv("../datasets/test_split.csv", index=False)
print("✅ Saved test split to datasets/test_split.csv")


print(f"Numeric scaler: mean → {num_scaler.mean_.round(2).tolist()} | scale → {num_scaler.scale_.round(2).tolist()}")
if target_scaler is not None:
    print(f"Target scaler:  mean={target_scaler.mean_[0]:.2f} W  scale={target_scaler.scale_[0]:.2f} W")
else:
    print("Target scaling: DISABLED (model predicts raw watts)")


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

# ═════════════════════════════════════════════════════════════════════════════════
# YOUR CUSTOM LOSS FUNCTION – Implement your own logic here!
# ═════════════════════════════════════════════════════════════════════════════════
#
# DATA DISTRIBUTION (job_table.csv):
#   green  (0-10kW)    : 172,112 jobs (93.75%)
#   yellow (10-25kW)   :   8,942 jobs ( 4.87%)
#   orange (25-50kW)   :   1,129 jobs ( 0.62%)
#   red    (50-100kW)  :     845 jobs ( 0.46%)
#   purple (100kW+)    :     578 jobs ( 0.31%)
#
# ─── WEIGHT STRATEGY OPTIONS ─────────────────────────────────────────────────
#
# Strategy 1 – Inverse Frequency: w_i = n_min / n_i
#   Strongest rebalancing. Risk: can make training unstable.
#   weights = [1.0, 0.68, 0.51, 0.065, 0.0034]
#
# Strategy 2 – Square Root Inverse Frequency: w_i = sqrt(n_min) / sqrt(n_i)
#   Recommended. Good balance between rebalancing and stability.
#   weights = [1.0, 0.83, 0.72, 0.25, 0.058]
#
# Strategy 3 – Log Inverse Frequency: w_i = log(n_max) / log(n_i)
#   Gentlest rebalancing. Barely changes the loss landscape.
#   weights = [1.92, 1.83, 1.71, 1.32, 1.0]
#
# Strategy 4 – Effective Number of Samples (Cui et al., beta=0.999):
#   w_i = (1 - beta) / (1 - beta^n_i), then normalized.
#   weights = [1.0, 0.73, 0.55, 0.075, 0.0034]
#
# ──────────────────────────────────────────────────────────────────────────────

class MineLoss(nn.Module):
    """
    WEIGHTED CATEGORICAL LOSS FUNCTION
    
    Applies different weights to the error based on target (actual power) ranges.
    Thresholds and weights are configurable lists.
    
    Default uses Strategy 2 (Square Root Inverse Frequency):
    - target >= 100000W:              weight = 1.0
    - target >= 50000W  and < 100000W: weight = 0.83
    - target >= 25000W  and < 50000W:  weight = 0.72
    - target >= 10000W  and < 25000W:  weight = 0.25
    - target < 10000W:                 weight = 0.058
    
    REQUIREMENTS:
    1. Return a SCALAR torch tensor (use torch.mean() or torch.sum())
    2. Must be DIFFERENTIABLE (use torch operations only)
    3. LOWER values = better predictions
    """
    def __init__(self, thresholds=None, weights=None):
        super().__init__()
        # Category thresholds in descending order: [100000, 50000, 25000, 10000]
        # These define boundaries: >= thresholds[0], >= thresholds[1], ..., < thresholds[-1], and all below
        self.thresholds = thresholds if thresholds is not None else [100000, 50000, 25000, 10000]
        # Weights for each category (must have len(thresholds) + 1 elements)
        # [weight_for_>=100k, weight_for_50k-100k, weight_for_25k-50k, weight_for_10k-25k, weight_for_<10k]
        # Using Strategy 2 – Square Root Inverse Frequency (recommended)
        self.weights = weights if weights is not None else [1.0, 0.73, 0.55, 0.075, 0.0034]
        
        if len(self.weights) != len(self.thresholds) + 1:
            raise ValueError(f"Weights list must have {len(self.thresholds) + 1} elements, got {len(self.weights)}")
    
    def forward(self, pred, target):
        """
        Args:
            pred: Model predictions (torch tensor, shape: [batch_size])
            target: Actual values (torch tensor, shape: [batch_size])
        
        Returns:
            Scalar torch tensor representing the loss
        """
        # Calculate raw error
        error = pred - target
        
        # Initialize weight tensor with the last weight (for lowest category)
        weights = torch.full_like(target, self.weights[-1], dtype=target.dtype)
        
        # Assign weights based on thresholds in descending order
        # For each threshold, apply the corresponding weight if target >= threshold
        for i, threshold in enumerate(self.thresholds):
            weights = torch.where(
                (pred+target)/2 >= threshold,
                torch.tensor(self.weights[i], device=target.device, dtype=target.dtype),
                weights
            )
        
        # Apply weights to absolute error
        weighted_abs_error = weights * torch.abs(error)
        
        # Return mean loss
        return torch.mean(weighted_abs_error)

# Select loss function
if args.loss == "mse":
    criterion = nn.MSELoss()
elif args.loss == "l1":
    criterion = nn.L1Loss()
elif args.loss == "huber":
    criterion = nn.HuberLoss(delta=1.0)
elif args.loss == "mine":
    criterion = MineLoss()
else:
    raise ValueError(f"Unknown loss function: {args.loss}")

loss_display_names = {
    "mse": "Mean Squared Error (MSE)",
    "l1": "Mean Absolute Error (L1)",
    "huber": "Huber Loss",
    "mine": "Custom Loss Function",
}

print(f"∅ Using {loss_display_names.get(args.loss, args.loss.upper())} loss function")
optimizer = Adam(model.parameters(), lr=args.learning_rate, weight_decay=args.weight_decay)

# -----------------------------------------------------------------------------
# 5 – Training loop with optional early stopping
# -----------------------------------------------------------------------------
print(f"▶ Training … [Loss: {loss_display_names.get(args.loss, args.loss.upper())}]")
patience_ctr, best_val = 0, float("inf")

# Track loss history for plotting
train_losses = []
val_losses = []
epochs_list = []

for epoch in range(1, args.epochs + 1):
    # ---- train ----
    model.train()
    running_loss, running_n = 0.0, 0
    for x, y in train_loader:
        x, y = x.to(DEVICE), y.to(DEVICE)
        optimizer.zero_grad()
        pred = model(x)
        loss = criterion(pred, y)
        loss.backward()
        optimizer.step()
        running_loss += loss.item() * x.size(0)
        running_n  += x.size(0)

    # Compute appropriate metric based on loss function
    avg_loss_tr = running_loss / running_n
    # When target scaling is active, multiply by scale to convert back to watts
    ts = target_scaler.scale_[0] if target_scaler is not None else 1.0
    if args.loss == "mse":
        metric_tr = math.sqrt(avg_loss_tr) * ts
        metric_name = "RMSE"
    elif args.loss == "l1":
        metric_tr = avg_loss_tr * ts
        metric_name = "MAE"
    elif args.loss == "huber":
        metric_tr = avg_loss_tr * ts
        metric_name = "Huber"
    elif args.loss == "mine":
        metric_tr = avg_loss_tr * ts
        metric_name = "Mine"
    else:
        metric_tr = avg_loss_tr * ts
        metric_name = "Loss"

    # ---- validation ----
    model.eval()
    val_loss, val_n = 0.0, 0
    with torch.no_grad():
        for x, y in val_loader:
            x, y = x.to(DEVICE), y.to(DEVICE)
            pred = model(x)
            val_loss += criterion(pred, y).item() * x.size(0)
            val_n  += x.size(0)

    # Compute validation metric
    avg_loss_val = val_loss / val_n
    if args.loss == "mse":
        metric_val = math.sqrt(avg_loss_val) * ts
    elif args.loss == "l1":
        metric_val = avg_loss_val * ts
    elif args.loss == "huber":
        metric_val = avg_loss_val * ts
    elif args.loss == "mine":
        metric_val = avg_loss_val * ts
    else:
        metric_val = avg_loss_val * ts
    
    print(f"Epoch {epoch:03d}   [{args.loss}]   {metric_name}_train={metric_tr:8.3f}{'':1s}   {metric_name}_val={metric_val:8.3f}")

    # Store loss history for plotting
    train_losses.append(metric_tr)
    val_losses.append(metric_val)
    epochs_list.append(epoch)

    # ---- early stopping ----
    if metric_val < best_val:
        best_val = metric_val
        patience_ctr = 0
        torch.save(model.state_dict(), "best_mlp.pt")
    else:
        patience_ctr += 1
        if patience_ctr > args.patience:
            print("⏹️  Early stopping triggered.")
            break

# ═════════════════════════════════════════════════════════════════════════════════
# Plot training history
# ═════════════════════════════════════════════════════════════════════════════════
print("\n✓ Generating training loss plots…")

fig, axes = plt.subplots(1, 2, figsize=(14, 5))

# Plot 1: Train vs Validation Loss
axes[0].plot(epochs_list, train_losses, 'b-', label='Train Loss', linewidth=2)
axes[0].plot(epochs_list, val_losses, 'r-', label='Validation Loss', linewidth=2)
axes[0].set_xlabel('Epoch', fontsize=12)
axes[0].set_ylabel(f'{metric_name} ({"raw watts" if not args.target_scaling else "scaled"})', fontsize=12)
axes[0].set_title(f'Training Progress - {metric_name} Loss', fontsize=14, fontweight='bold')
axes[0].legend(fontsize=11)
axes[0].grid(True, alpha=0.3)

# Plot 2: Zoomed-in (skip first few epochs for detail)
skip_epochs = min(5, len(epochs_list) // 5)
if len(epochs_list) > skip_epochs:
    axes[1].plot(epochs_list[skip_epochs:], train_losses[skip_epochs:], 'b-', label='Train Loss', linewidth=2)
    axes[1].plot(epochs_list[skip_epochs:], val_losses[skip_epochs:], 'r-', label='Validation Loss', linewidth=2)
    axes[1].set_xlabel('Epoch', fontsize=12)
    axes[1].set_ylabel(f'{metric_name}', fontsize=12)
    axes[1].set_title(f'Training Progress (Zoomed - from Epoch {skip_epochs+1})', fontsize=14, fontweight='bold')
else:
    axes[1].plot(epochs_list, train_losses, 'b-', label='Train Loss', linewidth=2)
    axes[1].plot(epochs_list, val_losses, 'r-', label='Validation Loss', linewidth=2)
    axes[1].set_xlabel('Epoch', fontsize=12)
    axes[1].set_ylabel(f'{metric_name}', fontsize=12)
    axes[1].set_title(f'Training Progress', fontsize=14, fontweight='bold')

axes[1].legend(fontsize=11)
axes[1].grid(True, alpha=0.3)

plt.tight_layout()

dataset_name_plot = Path(args.csv).stem if args.csv else "unknown_dataset"
script_dir_plot = Path(__file__).resolve().parent
plot_fname = script_dir_plot / f"training_loss_{dataset_name_plot}.png"
plt.savefig(plot_fname, dpi=150, bbox_inches='tight')
print(f"✅ Training loss plot saved → {plot_fname}")

plt.close()


# -----------------------------------------------------------------------------
# 6 – Bundle artefact for portable inference
# -----------------------------------------------------------------------------
print("∅ Saving artefact bundle …")

bundle = {
    "model_state_dict": torch.load("best_mlp.pt", map_location="cpu"),
    "feature_cols": feature_cols,
    "numeric_means": num_scaler.mean_.tolist(),
    "numeric_scales": num_scaler.scale_.tolist(),
    "known_users": known_users,  # for categorical user_id encoding
    "known_hours": known_hours,  # for categorical hour_of_day encoding
    "known_days": known_days,    # for categorical day_of_week encoding
    "known_nodes": known_nodes,  # for optional categorical nodes encoding
    "use_nodes_categorical": USE_NODES_CATEGORICAL,
    "ohe_columns": [],
    "target_mean": float(target_scaler.mean_[0]) if target_scaler is not None else 0.0,
    "target_scale": float(target_scaler.scale_[0]) if target_scaler is not None else 1.0,
    "target_scaling": args.target_scaling,
    "model_type": "mlp",
    "hidden": args.hidden,
    "dropout": args.dropout,
    "use_batchnorm": args.use_batchnorm,
    "loss": args.loss,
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
    
    # Extract time features
    from dataset_transformation import _extract_time_features, _encode_categorical_column
    df_test = _extract_time_features(df_test)

    # Build features using fitted transformers from parse_dataset
    # Numeric features
    num = num_scaler.transform(df_test[NUMERIC_COLS]).astype(np.float32)
    num_sp = sparse.csr_matrix(num)
    
    # Categorical features (user_id) using known_users from training
    from dataset_transformation import _encode_categorical_user_id
    cat_user_sp, _ = _encode_categorical_user_id(df_test, known_users=known_users, fit=False)
    
    # Categorical features (hour_of_day, day_of_week) using known values from training
    cat_hour_sp, _ = _encode_categorical_column(df_test, 'hour_of_day', known_hours, fit=False)
    cat_day_sp, _ = _encode_categorical_column(df_test, 'day_of_week', known_days, fit=False)

    sparse_parts = [num_sp, cat_user_sp, cat_hour_sp, cat_day_sp]

    if USE_NODES_CATEGORICAL:
        from dataset_transformation import _encode_nodes_multi_hot
        cat_nodes_sp, _ = _encode_nodes_multi_hot(df_test, known_nodes=known_nodes, fit=False, col_name="nodes")
        sparse_parts.append(cat_nodes_sp)
    
    # Combine numeric + categorical: [numeric | user | hour | day | optional_nodes]
    X_future_file = sparse.hstack(sparse_parts, format='csr').astype(np.float32)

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
    "loss_function": args.loss,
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
        f"Linear({args.hidden}->{args.hidden//2})->" \
        f"{'BN->' if args.use_batchnorm else ''}ReLU->Drop({args.dropout})->" \
        f"Linear({args.hidden//2}->{args.hidden//4})->" \
        f"{'BN->' if args.use_batchnorm else ''}ReLU->Drop({args.dropout})->Linear({args.hidden//4}->1)"
    )

    row = {
        "timestamp_utc": datetime.utcnow().isoformat(),
        "dataset_csv": str(args.csv),
        "dataset_name": dataset_name,
        "hidden": args.hidden,
        "dropout": args.dropout,
        "use_batchnorm": bool(args.use_batchnorm),
        "loss": args.loss,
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

# ═════════════════════════════════════════════════════════════════════════════════
# 8 – Analyze errors by power ranges (MineLoss categories)
# ═════════════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 100)
print("DETAILED ERROR ANALYSIS BY POWER RANGES (MineLoss Categories)")
print("=" * 100)

try:
    # Categorize predictions by MineLoss power ranges
    def categorize_power_range(wattage):
        """Categorize by MineLoss power ranges"""
        if wattage < 10000:
            return "green (0-10kW)"
        elif wattage < 25000:
            return "yellow (10-25kW)"
        elif wattage < 50000:
            return "orange (25-50kW)"
        elif wattage < 100000:
            return "red (50-100kW)"
        else:
            return "purple (100kW+)"
    
    # Apply categorization
    results_df['power_range'] = results_df['y_true'].apply(categorize_power_range)
    
    # Display error statistics by power range
    power_ranges_order = ["green (0-10kW)", "yellow (10-25kW)", "orange (25-50kW)", 
                          "red (50-100kW)", "purple (100kW+)"]
    
    print(f"\n{'Power Range':<20} {'Samples':>12} {'Avg Error':>12} {'Median':>12} {'Std Dev':>12} {'Min':>12} {'Max':>12}")
    print("-" * 100)
    
    range_summary = []
    for range_name in power_ranges_order:
        range_data = results_df[results_df['power_range'] == range_name]
        
        if len(range_data) > 0:
            count = len(range_data)
            avg_error = range_data['pct_error'].mean()
            median_error = range_data['pct_error'].median()
            std_error = range_data['pct_error'].std()
            min_error = range_data['pct_error'].min()
            max_error = range_data['pct_error'].max()
            
            range_summary.append({
                'range': range_name,
                'count': count,
                'avg': avg_error,
                'median': median_error,
                'std': std_error,
                'min': min_error,
                'max': max_error
            })
            
            print(f"{range_name:<20} {count:>12,} {avg_error:>11.2f}% {median_error:>11.2f}% {std_error:>11.2f}% {min_error:>11.2f}% {max_error:>11.2f}%")
    
    print("-" * 100)
    
    # Save range summary to file
    range_summary_df = pd.DataFrame(range_summary)
    range_summary_path = script_dir / f"error_by_range_{dataset_name}.csv"
    range_summary_df.to_csv(range_summary_path, index=False)
    print(f"\n✅ Saved error breakdown by range → {range_summary_path}")
    
except Exception as _e:
    print(f"⚠️  Failed to calculate error analysis by power ranges: {_e}")

# Optionally run calc_avg_pct_error.py for additional validation
try:
    import subprocess
    import sys
    
    calc_script = script_dir / "calc_avg_pct_error.py"
    if calc_script.exists():
        print("\n" + "=" * 100)
        print("VALIDATION: Running calc_avg_pct_error.py")
        print("=" * 100)
        result = subprocess.run(
            [sys.executable, str(calc_script), "-f", str(pred_fname)],
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode == 0:
            print(result.stdout)
        else:
            print(f"⚠️  Error running validation script:")
            print(result.stderr)
except Exception as _e:
    pass  # Silent fail for optional validation