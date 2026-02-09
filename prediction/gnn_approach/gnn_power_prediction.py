"""
Train a power-prediction model using a **residual GNN** (Graph Neural Network) for the workload
traces presented in *"Power-Aware Scheduling for Multi-Center HPC Electricity Cost Optimisation."*

Key improvements vs. the original research code
------------------------------------------------
1. **Categorical handling** – everything is one-hot encoded with
   `sklearn.preprocessing.OneHotEncoder(handle_unknown="ignore")` so no
   artificial ordering is introduced.
2. **Time-ordered split** – first `cut` % of rows by `start_time` go to the
   *train/val* bucket, the remaining % are held out for *future* test.
   Inside the split we apply (1-validation_split) for training and validation_split for validation
   *contiguously* to preserve temporal structure.
3. **Model variants** – use residual GNN (default). Batch-norm is optional and
   dropout is supported.
4. **Early stopping** with configurable patience.
5. **Inference utilities** cope gracefully with unseen categories: they
   simply yield an all-zeros one-hot vector for that level.
6. **Multiple loss functions** including custom weighted loss for power ranges.

Run:
    python gnn_power_prediction.py \
        --csv ../datasets/job_table.csv \
        --use_batchnorm \
        --loss mine

Produces:
    best_gnn.pt               – raw model weights (picked by val metric)
    gnn_power_predictor.pth   – full bundle (weights + encoders)
"""

from __future__ import annotations

import argparse, json, math, os, re
from pathlib import Path
from typing import Dict, List
from datetime import datetime

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.loader import DataLoader
from torch.optim import Adam
from torch_geometric.data import Data
from torch_geometric.utils import to_undirected, add_self_loops
from sklearn.neighbors import NearestNeighbors

from dataset_transformation import parse_dataset
from constants import *

pd.set_option("display.max_columns", None)

# ─────────────────────────────────────────────────────────────────────────────
# 1 – CLI & constants
# ─────────────────────────────────────────────────────────────────────────────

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
parser.add_argument("--batch_nodes", type=int, default=100, help="how many graph nodes per PyG mini-graph")
parser.add_argument("--hidden", type=int, default=1024, help="hidden feature width")
parser.add_argument("--dropout", type=float, default=0, help="dropout probability (0 = off)")
parser.add_argument("--use_batchnorm", action="store_true", help="add BatchNorm layers – off by default")
parser.add_argument("--epochs", type=int, default=300)
parser.add_argument("--k_knn", type=int, default=50, help="k-nn neighbors for graph construction")
parser.add_argument("--cut", type=float, default=0.04, help="Fraction of oldest jobs for train+val")
parser.add_argument("--validation_split", type=float, default=0.2, help="Validation split within train+val")
parser.add_argument("--batch_size", type=int, default=16)
parser.add_argument("--learning_rate", type=float, default=1e-4)
parser.add_argument("--weight_decay", type=float, default=1e-4)
parser.add_argument("--patience", type=int, default=3, help="early-stopping patience (epochs)")
parser.add_argument("--loss", choices=["mse", "l1", "huber", "smoothl1", "logcosh", "quantile", "weighted", "mine"],
                    default="mine", help="Loss function")
parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
parser.add_argument("--charts", action="store_true", help="show power consumption chart for 7 random jobs")
args = parser.parse_args()

DEVICE = torch.device(args.device)

# ─────────────────────────────────────────────────────────────────────────────
# 2 – Load CSV & basic cleaning
# ─────────────────────────────────────────────────────────────────────────────

print("▶ Loading", args.csv)
df = pd.read_csv(args.csv)
print(df.head())

if args.charts:
    import charts
    charts.power_consumption_chart(df)

# Parse dataset with improved splitting
(
    X_train, y_train,
    X_val, y_val,
    X_future, y_future,
    feature_scaler, target_scaler, ohe,
    ohe_feature_names, feature_cols,
    train_df, val_df, future_test_df,
) = parse_dataset(df, args)

# Save test split
future_test_df.to_csv("../datasets/test_split.csv", index=False)
print("✅ Saved test split to datasets/test_split.csv")

print(f"Numeric scaler: mean → {feature_scaler.mean_.round(2).tolist()} | scale → {feature_scaler.scale_.round(2).tolist()}")
print(f"Target scaler:  mean={target_scaler.mean_[0]:.2f} W  scale={target_scaler.scale_[0]:.2f} W")

# ─────────────────────────────────────────────────────────────────────────────
# 3 – Attach dense features to DataFrames for graph construction
# ─────────────────────────────────────────────────────────────────────────────

def _attach_features_and_targets(df_obj, X_sparse, y_arr):
    """Convert sparse features to dense and attach to DataFrame."""
    dense = X_sparse.toarray().astype(np.float32)
    df_obj = df_obj.reset_index(drop=True)
    df_obj["features"] = list(dense)
    df_obj["y_scaled"] = list(y_arr.astype(np.float32))
    return df_obj

train_df = _attach_features_and_targets(train_df, X_train, y_train)
val_df = _attach_features_and_targets(val_df, X_val, y_val)
future_test_df = _attach_features_and_targets(future_test_df, X_future, y_future)

# ─────────────────────────────────────────────────────────────────────────────
# 4 – Load GNN model
# ─────────────────────────────────────────────────────────────────────────────

from models.power_gnn import PowerGNN

model = PowerGNN(len(feature_cols), hidden=args.hidden, dropout=args.dropout,
                 use_batchnorm=args.use_batchnorm).to(DEVICE)

# ─────────────────────────────────────────────────────────────────────────────
# 5 – Loss functions
# ─────────────────────────────────────────────────────────────────────────────

class LogCoshLoss(nn.Module):
    """Log-Cosh loss: log(cosh(x)) ≈ (x**2) / 2 for small x, |x| - log(2) for large x"""
    def forward(self, pred, target):
        x = pred - target
        return torch.mean(x + torch.nn.functional.softplus(-2.0 * x) - torch.log(torch.tensor(2.0, device=x.device)))

class QuantileLoss(nn.Module):
    """Quantile loss (pinball loss) for median regression (quantile=0.5)"""
    def __init__(self, quantile=0.5):
        super().__init__()
        self.quantile = quantile
    
    def forward(self, pred, target):
        error = target - pred
        return torch.mean(torch.max((self.quantile - 1) * error, self.quantile * error))

class WeightedMSEL1Loss(nn.Module):
    """Weighted combination: alpha * MSE + (1-alpha) * L1"""
    def __init__(self, alpha=0.5):
        super().__init__()
        self.alpha = alpha
        self.mse_loss = nn.MSELoss()
        self.l1_loss = nn.L1Loss()
    
    def forward(self, pred, target):
        return self.alpha * self.mse_loss(pred, target) + (1 - self.alpha) * self.l1_loss(pred, target)

class MineLoss(nn.Module):
    """
    WEIGHTED CATEGORICAL LOSS FUNCTION
    
    Applies different weights to the error based on target (actual power) ranges.
    Uses Strategy 2 (Sqrt Inverse Frequency) for best stability/rebalancing trade-off.
    """
    def __init__(self, thresholds=None, weights=None):
        super().__init__()
        self.thresholds = thresholds if thresholds is not None else [200000, 100000, 75000, 50000, 35000, 25000, 15000, 10000, 5000, 2500, 1000, 800, 650, 500]
        self.weights = weights if weights is not None else [1.0, 0.0986, 0.1346, 0.0943, 0.1220, 0.0634, 0.0191, 0.00747, 0.00530, 0.00511, 0.00152, 0.00155, 0.00162, 0.000799, 0.4667]
        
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
        error = pred - target
        weights = torch.full_like(target, self.weights[-1], dtype=target.dtype)
        
        for i, threshold in enumerate(self.thresholds):
            weights = torch.where(
                target >= threshold,
                torch.tensor(self.weights[i], device=target.device, dtype=target.dtype),
                weights
            )
        
        weighted_abs_error = weights * torch.abs(error)
        return torch.sum(weighted_abs_error)

# Select loss function
if args.loss == "mse":
    criterion = nn.MSELoss()
elif args.loss == "l1":
    criterion = nn.L1Loss()
elif args.loss == "huber":
    criterion = nn.HuberLoss(delta=1.0)
elif args.loss == "smoothl1":
    criterion = nn.SmoothL1Loss(beta=1.0)
elif args.loss == "logcosh":
    criterion = LogCoshLoss()
elif args.loss == "quantile":
    criterion = QuantileLoss(quantile=0.5)
elif args.loss == "weighted":
    criterion = WeightedMSEL1Loss(alpha=0.5)
elif args.loss == "mine":
    criterion = MineLoss()
else:
    raise ValueError(f"Unknown loss function: {args.loss}")

loss_display_names = {
    "mse": "Mean Squared Error (MSE)",
    "l1": "Mean Absolute Error (L1)",
    "huber": "Huber Loss",
    "smoothl1": "Smooth L1 Loss",
    "logcosh": "Log-Cosh Loss",
    "quantile": "Quantile Loss (Median)",
    "weighted": "Weighted MSE+L1 (0.5 each)",
    "mine": "Custom Loss Function",
}

print(f"∅ Using {loss_display_names.get(args.loss, args.loss.upper())} loss function")
optimizer = Adam(model.parameters(), lr=args.learning_rate, weight_decay=args.weight_decay)

# ─────────────────────────────────────────────────────────────────────────────
# 5 – Evaluation utilities
# ─────────────────────────────────────────────────────────────────────────────

def group_rmse_scale(
    pred: torch.Tensor,
    target: torch.Tensor,
    scale: float,
    mean: float,
    bin_edges: list | None = None,
) -> dict:
    """
    Compute RMSE in real-world units per target-value group.

    Args:
        pred: Predictions (torch.Tensor), scaled.
        target: Ground truth (torch.Tensor), scaled.
        scale: target_scaler.scale_[0]
        mean: target_scaler.mean_[0]
        bin_edges: Optional list of lower edges (e.g. [0, 500, 1000]) in real units.
                   If provided, bins will be [edge0-edge1), [edge1-edge2), ..., [last-inf).
                   If None, falls back to 3 equal-width bins based on observed min/max.
    Returns:
        dict mapping labels like "0-500W" or "1000-infW" to RMSE.
    """
    # inverse-transform to real Watts
    pred_w = pred.view(-1).detach().cpu().numpy() * scale + mean
    target_w = target.view(-1).detach().cpu().numpy() * scale + mean

    if bin_edges is None:
        # fallback: equal-width using 3 bins covering observed range
        min_val, max_val = target_w.min(), target_w.max()
        edges = np.linspace(min_val, max_val, 4)  # produces 3 intervals
    else:
        # use provided edges, ensure sorted and non-negative
        edges = np.array(sorted(bin_edges), dtype=float)

    results = {}
    for i in range(len(edges)):
        low = edges[i]
        if i + 1 < len(edges):
            high = edges[i + 1]
            mask = (target_w >= low) & (target_w < high)
            label = f"{int(low)}-{int(high)}W"
        else:
            # last bin: low to infinity, include anything >= low
            mask = (target_w >= low)
            label = f"{int(low)}-infW"

        if mask.sum() == 0:
            rmse = float("nan")
        else:
            rmse = math.sqrt(np.mean((pred_w[mask] - target_w[mask]) ** 2))

        results[label] = rmse

    return results


def group_rmse(
    pred: torch.Tensor,
    target: torch.Tensor,
    scale: float,
    mean: float,
    bin_edges: list | None = None
):
    return group_rmse_scale(pred, target, scale, mean, bin_edges=bin_edges)

# ─────────────────────────────────────────────────────────────────────────────
# 6 – Graph construction utilities
# ─────────────────────────────────────────────────────────────────────────────

def make_graph_from_block(block_df, k_knn):
    """
    block_df must contain:
        - 'features'  : np.ndarray shape (n_nodes, n_feats)
        - 'y_scaled'  : np.ndarray shape (n_nodes,)
    Returns: torch_geometric.data.Data
    """
    x = torch.tensor(np.vstack(block_df["features"].values),
                     dtype=torch.float32)
    y = torch.tensor(block_df["y_scaled"].values,
                     dtype=torch.float32).unsqueeze(1)  # shape (n,1)

    n = x.size(0)
    if n == 1:                     # degenerate, no neighbours
        edge_index = torch.empty((2, 0), dtype=torch.long)
    else:
        k = min(k_knn, n - 1)
        nbrs = NearestNeighbors(n_neighbors=k + 1, metric="euclidean")
        nbrs.fit(x.cpu().numpy())
        _, idx = nbrs.kneighbors(x.cpu().numpy())

        row = np.repeat(np.arange(n), k)
        col = idx[:, 1:].reshape(-1)
        edge_index = torch.tensor(np.vstack([row, col]), dtype=torch.long)
        edge_index = to_undirected(edge_index, num_nodes=n)
        edge_index, _ = add_self_loops(edge_index, num_nodes=n)

    return Data(x=x, y=y, edge_index=edge_index)

def build_epoch_graphs(df, *, batch_nodes: int, k_knn: int):
    """
    Randomly shuffles rows, chops them into chunks of `batch_nodes`,
    turns each chunk into a graph. Called once **at the start of every epoch**.
    """
    indices = np.random.permutation(len(df))
    graphs = []
    for start in range(0, len(indices), batch_nodes):
        block_idx = indices[start:start + batch_nodes]
        block_df = df.iloc[block_idx]
        graphs.append(make_graph_from_block(block_df, k_knn))
    return graphs

# ─────────────────────────────────────────────────────────────────────────────
# 7 – Training loop with early stopping
# ─────────────────────────────────────────────────────────────────────────────

print(f"▶ Training … [Loss: {loss_display_names.get(args.loss, args.loss.upper())}]")
patience_ctr, best_val = 0, float("inf")

# Track training history
history = {
    'epoch': [],
    'train_rmse': [],
    'val_rmse': []
}

for epoch in range(1, args.epochs + 1):
    # Build fresh graphs for this epoch
    train_graphs = build_epoch_graphs(train_df, batch_nodes=args.batch_nodes, k_knn=args.k_knn)
    val_graphs = build_epoch_graphs(val_df, batch_nodes=args.batch_nodes, k_knn=args.k_knn)
    
    train_loader = DataLoader(train_graphs, batch_size=args.batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_graphs, batch_size=args.batch_size, shuffle=False, num_workers=0)
    
    # ---- train ----
    model.train()
    tr_loss, tr_n = 0.0, 0
    for g in train_loader:
        g = g.to(DEVICE)
        optimizer.zero_grad()
        pred = model(g)
        loss = criterion(pred, g.y)
        loss.backward()
        optimizer.step()
        tr_loss += loss.item() * g.num_nodes
        tr_n  += g.num_nodes

    # Compute training metric
    avg_loss_tr = tr_loss / tr_n
    if args.loss == "mse":
        metric_tr = math.sqrt(avg_loss_tr) * target_scaler.scale_[0]
        metric_name = "RMSE"
    elif args.loss == "l1":
        metric_tr = avg_loss_tr * target_scaler.scale_[0]
        metric_name = "MAE"
    elif args.loss == "huber":
        metric_tr = avg_loss_tr * target_scaler.scale_[0]
        metric_name = "Huber"
    elif args.loss == "smoothl1":
        metric_tr = avg_loss_tr * target_scaler.scale_[0]
        metric_name = "SmoothL1"
    elif args.loss == "logcosh":
        metric_tr = avg_loss_tr
        metric_name = "LogCosh"
    elif args.loss == "quantile":
        metric_tr = avg_loss_tr * target_scaler.scale_[0]
        metric_name = "Quantile"
    elif args.loss == "weighted":
        metric_tr = avg_loss_tr * target_scaler.scale_[0]
        metric_name = "Weighted"
    elif args.loss == "mine":
        metric_tr = avg_loss_tr * target_scaler.scale_[0]
        metric_name = "Mine"
    else:
        metric_tr = avg_loss_tr
        metric_name = "Loss"

    # ---- validation ----
    model.eval()
    val_loss, val_n = 0.0, 0
    with torch.no_grad():
        for g in val_loader:
            g = g.to(DEVICE)
            pred = model(g)
            loss = criterion(pred, g.y)
            val_loss += loss.item() * g.num_nodes
            val_n  += g.num_nodes

    # Compute validation metric using same approach
    avg_loss_val = val_loss / val_n
    if args.loss == "mse":
        metric_val = math.sqrt(avg_loss_val) * target_scaler.scale_[0]
    elif args.loss == "l1":
        metric_val = avg_loss_val * target_scaler.scale_[0]
    elif args.loss == "huber":
        metric_val = avg_loss_val * target_scaler.scale_[0]
    elif args.loss == "smoothl1":
        metric_val = avg_loss_val * target_scaler.scale_[0]
    elif args.loss == "logcosh":
        metric_val = avg_loss_val
    elif args.loss == "quantile":
        metric_val = avg_loss_val * target_scaler.scale_[0]
    elif args.loss == "weighted":
        metric_val = avg_loss_val * target_scaler.scale_[0]
    elif args.loss == "mine":
        metric_val = avg_loss_val * target_scaler.scale_[0]
    else:
        metric_val = avg_loss_val
    
    print(f"Epoch {epoch:03d}   [{args.loss}]   {metric_name}_train={metric_tr:8.3f}{'':1s}   {metric_name}_val={metric_val:8.3f}")

    # Store history
    history['epoch'].append(epoch)
    history['train_rmse'].append(metric_tr)
    history['val_rmse'].append(metric_val)

    # ---- early stopping ----
    if metric_val < best_val:
        best_val = metric_val
        patience_ctr = 0
        torch.save(model.state_dict(), "best_gnn.pt")
    else:
        patience_ctr += 1
        if patience_ctr > args.patience:
            print("⏹️  Early stopping triggered.")
            break

# Save training history to CSV
history_df = pd.DataFrame(history)
history_df.to_csv("history/training_history.csv", index=False)
print(f"✅ Training history saved to history/training_history.csv")

# ─────────────────────────────────────────────────────────────────────────────
# 8 – Load best model and evaluate on test set
# ─────────────────────────────────────────────────────────────────────────────

print("\n▶ Loading best model and evaluating on test set …")
model.load_state_dict(torch.load("best_gnn.pt", map_location=DEVICE))
model.eval()

# Build test graphs
test_graphs = build_epoch_graphs(future_test_df, batch_nodes=args.batch_nodes, k_knn=args.k_knn)
test_loader = DataLoader(test_graphs, batch_size=args.batch_size, shuffle=False, num_workers=0)

# Run inference on test set
test_se, test_n = 0.0, 0
all_test_pred, all_test_true = [], []
with torch.no_grad():
    for g in test_loader:
        g = g.to(DEVICE)
        out = model(g)
        all_test_pred.append(out.cpu())
        all_test_true.append(g.y.cpu())
        loss = criterion(out, g.y)
        test_se += loss.item() * g.num_nodes
        test_n += g.num_nodes

test_preds = torch.cat(all_test_pred, dim=0)
test_trues = torch.cat(all_test_true, dim=0)

# Compute test metrics
test_mse = test_se / test_n

# Inverse-transform to real Watts
test_pred_w = test_preds.view(-1).detach().cpu().numpy() * target_scaler.scale_[0] + target_scaler.mean_[0]
test_target_w = test_trues.view(-1).detach().cpu().numpy() * target_scaler.scale_[0] + target_scaler.mean_[0]

# Compute detailed metrics
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

mae = mean_absolute_error(test_target_w, test_pred_w)
rmse = math.sqrt(mean_squared_error(test_target_w, test_pred_w))
r2 = r2_score(test_target_w, test_pred_w)
mape = np.mean(np.abs((test_target_w - test_pred_w) / test_target_w)) * 100

print(f"\n{'='*70}")
print(f"TEST SET EVALUATION RESULTS")
print(f"{'='*70}")
print(f"Number of test samples: {len(test_target_w)}")
print(f"\nMetrics:")
print(f"  • RMSE: {rmse:.3f} W")
print(f"  • MAE:  {mae:.3f} W")
print(f"  • MAPE: {mape:.2f} %")
print(f"  • R²:   {r2:.4f}")

print(f"\nPrediction Statistics:")
print(f"  • Predictions: min={test_pred_w.min():.1f}W, max={test_pred_w.max():.1f}W, mean={test_pred_w.mean():.1f}W, std={test_pred_w.std():.1f}W")
print(f"  • Targets:     min={test_target_w.min():.1f}W, max={test_target_w.max():.1f}W, mean={test_target_w.mean():.1f}W, std={test_target_w.std():.1f}W")

# Group-wise evaluation
print(f"\nGroup-wise RMSE (power ranges):")
test_group_rmses = group_rmse_scale(test_preds, test_trues, target_scaler.scale_[0], target_scaler.mean_[0], bin_edges=[0, 550, 750])
for label, rmse_val in test_group_rmses.items():
    if not np.isnan(rmse_val):
        print(f"  • {label}: {rmse_val:.3f} W")

print(f"{'='*70}\n")

# Calculate error statistics including percentages
percent_errors = np.abs((test_target_w - test_pred_w) / test_target_w) * 100
abs_errors = np.abs(test_target_w - test_pred_w)
avg_pct_error = np.mean(percent_errors)
median_pct_error = np.median(percent_errors)

print(f"Error Percentage Statistics:")
print(f"  • Average Error %:  {avg_pct_error:.2f} %")
print(f"  • Median Error %:   {median_pct_error:.2f} %")
print(f"  • Min Error %:      {np.min(percent_errors):.2f} %")
print(f"  • Max Error %:      {np.max(percent_errors):.2f} %")
print(f"  • Std Dev %:        {np.std(percent_errors):.2f} %\n")

# Create history folder if it doesn't exist
import os
os.makedirs("history", exist_ok=True)

# Save test results to CSV
test_results_df = pd.DataFrame({
    'predicted_power_w': test_pred_w,
    'actual_power_w': test_target_w,
    'error_w': test_pred_w - test_target_w,
    'abs_error_w': abs_errors,
    'percent_error': percent_errors
})
test_results_df.to_csv("test_predictions.csv", index=False)
print(f"✅ Test predictions saved to test_predictions.csv")

# Save comprehensive metrics with timestamp
from datetime import datetime
timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

# Create summary metrics dataframe
summary_metrics = pd.DataFrame({
    'timestamp': [timestamp],
    'loss_function': [args.loss],
    'rmse_w': [rmse],
    'mae_w': [mae],
    'mape_percent': [mape],
    'avg_error_percent': [avg_pct_error],
    'median_error_percent': [median_pct_error],
    'r2_score': [r2],
    'num_test_samples': [len(test_target_w)],
    'hidden_dim': [args.hidden],
    'dropout': [args.dropout],
    'batch_nodes': [args.batch_nodes],
    'k_knn': [args.k_knn],
    'learning_rate': [args.learning_rate],
    'patience': [args.patience],
    'use_batchnorm': [args.use_batchnorm],
})

summary_file = f"history/eval_summary_{timestamp}.csv"
summary_metrics.to_csv(summary_file, index=False)
print(f"✅ Summary metrics saved to {summary_file}")

# Save detailed predictions to history
detailed_file = f"history/predictions_detailed_{timestamp}.csv"
test_results_df.to_csv(detailed_file, index=False)
print(f"✅ Detailed predictions saved to {detailed_file}")

# Append to cumulative results
cumulative_file = "history/all_evaluation_results.csv"
if os.path.exists(cumulative_file):
    all_results = pd.read_csv(cumulative_file)
    all_results = pd.concat([all_results, summary_metrics], ignore_index=True)
else:
    all_results = summary_metrics

all_results.to_csv(cumulative_file, index=False)
print(f"✅ Cumulative results updated in {cumulative_file}")

# Save evaluation metrics  
eval_metrics = {
    'metric': ['RMSE', 'MAE', 'MAPE', 'R2', 'Avg Error %', 'Median Error %'],
    'value': [rmse, mae, mape, r2, avg_pct_error, median_pct_error]
}
eval_df = pd.DataFrame(eval_metrics)
eval_df.to_csv("history/test_evaluation_metrics.csv", index=False)
print(f"✅ Evaluation metrics saved to history/test_evaluation_metrics.csv")

# Save group-wise metrics
group_metrics_df = pd.DataFrame({
    'power_range': list(test_group_rmses.keys()),
    'rmse_w': list(test_group_rmses.values())
})
group_metrics_df.to_csv("history/test_group_wise_metrics.csv", index=False)
print(f"✅ Group-wise metrics saved to history/test_group_wise_metrics.csv")

# ─────────────────────────────────────────────────────────────────────────────
# 9 – Save artefact bundle
# ─────────────────────────────────────────────────────────────────────────────

print("∅ Saving final bundle …")

bundle = {
    "model_state_dict": torch.load("best_gnn.pt", map_location="cpu"),
    "feature_cols": feature_cols,
    "numeric_means": feature_scaler.mean_.tolist(),
    "numeric_scales": feature_scaler.scale_.tolist(),
    "ohe_columns": ohe_feature_names,
    "categorical_cols": CATEGORICAL_COLS,
    "target_mean": float(target_scaler.mean_[0]),
    "target_scale": float(target_scaler.scale_[0]),
    "model_type": "gnn",
    "hidden": args.hidden,
    "dropout": args.dropout,
    "use_batchnorm": args.use_batchnorm,
}

torch.save(bundle, "gnn_power_predictor.pth")
print("✅ Bundle saved → gnn_power_predictor.pth")

# ─────────────────────────────────────────────────────────────────────────────
# 10 – Convenience: lightweight inference API
# ─────────────────────────────────────────────────────────────────────────────

def _load_bundle(path: str | Path):
    b = torch.load(path, map_location=DEVICE)
    mdl = PowerGNN(len(b["feature_cols"]), hidden=b["hidden"],
                  dropout=b["dropout"], use_batchnorm=b["use_batchnorm"]).to(DEVICE)
    mdl.load_state_dict(b["model_state_dict"])
    mdl.eval()
    return b, mdl


def predict_power(job_dict: Dict) -> float:
    """Given a *single* job row (raw feature space) → predicted W / node.

    Unknown categorical levels are silently ignored (vector stays all-zeros).
    """
    bundle, mdl = _load_bundle("gnn_power_predictor.pth")

    # numeric ------------------------------------------------------------------
    num_vec = np.array([job_dict[c] for c in NUMERIC_COLS], dtype=np.float32)
    num_vec = (num_vec - np.array(bundle["numeric_means"])) / np.array(bundle["numeric_scales"])

    # categorical --------------------------------------------------------------
    cat_vec = np.zeros(len(bundle["ohe_columns"]), dtype=np.float32)
    for col in bundle["categorical_cols"]:
        lvl = str(job_dict[col])
        key = f"{col}_{lvl}"
        if key in bundle["ohe_columns"]:
            cat_vec[bundle["ohe_columns"].index(key)] = 1.0  # else leave zero

    feats = np.hstack([num_vec, cat_vec]).reshape(1, -1)
    x = torch.tensor(feats, dtype=torch.float32, device=DEVICE)

    g = Data(x=x, y=torch.zeros((1, 1), device=DEVICE),
             edge_index=torch.empty((2, 0), dtype=torch.long, device=DEVICE))

    with torch.no_grad():
        pred_norm = mdl(g).cpu().item()
    pred_watts = pred_norm * bundle["target_scale"] + bundle["target_mean"]
    return float(pred_watts)


if __name__ == "__main__":
    demo_job = df.iloc[0].to_dict()
    pred = predict_power(demo_job)
    actual = demo_job[TARGET_COL]
    print("\nExample inference →  pred={:.1f} W   actual={:.1f} W".format(pred, actual))
