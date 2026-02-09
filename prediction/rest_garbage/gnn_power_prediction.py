# ------------------------------------------------------------
# gnn_power_prediction.py
# ------------------------------------------------------------
"""
Train a power-prediction model (GNN or MLP) for the workload traces
presented in *“Power-Aware Scheduling for Multi-Center HPC Electricity
Cost Optimisation.”*

Key differences versus the original research code
-------------------------------------------------
1. **Categorical handling** – everything is one-hot encoded with
   `sklearn.preprocessing.OneHotEncoder(handle_unknown="ignore")` so no
   artificial ordering is introduced.
2. **Time-ordered split** – first 30 % of rows by `start_time` go to the
   *train/val* bucket, the remaining 70 % are held out for
   *future* test.  Inside the 30 % slice we take the first 80 % for
   training and the last 20 % for validation *contiguously* to preserve
   temporal structure.
3. **Model variants** – pick either a residual GNN (**default**) or a
   vanilla MLP via `--model {gnn,mlp}`.  Batch-norm is optional and
   dropout is supported.
4. **Early stopping** is back on (patience = 15 by default).
5. **Inference utilities** cope gracefully with unseen categories: they
   simply yield an all-zeros one-hot vector for that level.

Run:
    python gnn_power_prediction.py \
        --csv ../datasets/job_table.csv \
        

The script produces two artefacts:
    best_gnn.pt               – raw model weights (picked by val RMSE)
    gnn_power_predictor.pth   – full bundle (weights + encoders)
"""

from __future__ import annotations

import argparse, json, math, os, re
from pathlib import Path
from typing import Dict, List

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from dataset_transformation import parse_dataset
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.loader import DataLoader
from torch.optim import Adam

from torch_geometric.data import Data

from torch_geometric.utils import to_undirected, add_self_loops
from sklearn.neighbors import NearestNeighbors
import torch
import numpy as np

import math

pd.set_option("display.max_columns", None)

# ---------------------------------------------------------------------
# 1 – CLI & constants
# ---------------------------------------------------------------------
parser = argparse.ArgumentParser()
parser.add_argument("--csv", required=True, help="CSV with job traces")
parser.add_argument("--batch_nodes", type=int, default=1000, help="how many graph nodes per PyG mini-graph")
parser.add_argument("--hidden", type=int, default=256, help="hidden feature width")
parser.add_argument("--dropout", type=float, default=0.3, help="dropout probability (0 = off)")
parser.add_argument("--use_batchnorm", action="store_true", help="add BatchNorm layers – off by default")
parser.add_argument("--epochs", type=int, default=300)
parser.add_argument("--patience", type=int, default=3, help="early-stopping patience (epochs)")
parser.add_argument("--k_knn", type=int, default=5, help="This is the value for k-nn neighbors")
parser.add_argument("--cut", type=float, default=0.3, help="We are splitting into cut and (1-cut) the dataset. We train on the cut part")
parser.add_argument("--validation_split", type=float, default=0.2, help="We are splitting into cut and (1-cut) the dataset. We train on the cut part")
parser.add_argument("--batch_size", type=int, default=16)
parser.add_argument("--learning_rate", type=float, default=1e-4)
parser.add_argument("--weight_decay", type=float, default=1e-4)
parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
parser.add_argument("--charts", action="store_true", help="show power consumption chart for 7 random jobs")
args = parser.parse_args()

DEVICE = torch.device(args.device)

# Raw columns we care about ---------------------------------------------------
from constants import *

# ---------------------------------------------------------------------
# 2 – Load CSV & basic cleaning
# ---------------------------------------------------------------------
print("▶ Loading", args.csv)
df = pd.read_csv(args.csv)
print(df.head())

if args.charts:
    import charts
    charts.power_consumption_chart(df)

# parse_dataset returns (X_train, y_train, X_val, y_val, X_future, y_future,
#  num_scaler, y_scaler, cat_ohe, ohe_feature_names, feature_cols,
#  train_df, val_df, future_test_df)
(
    X_train, y_train,
    X_val, y_val,
    X_future, y_future,
    feature_scaler, target_scaler, ohe,
    ohe_feature_names, feature_cols,
    train_df, val_df, future_test_df,
) = parse_dataset(df, args)

print(f"Regarding target scaler: mean={target_scaler.mean_[0]:.2f} W, scale={target_scaler.scale_[0]:.2f} W")

# Attach per-row dense feature arrays and scaled targets required by the GNN
def _attach_features_and_targets(df_obj, X_sparse, y_arr):
    dense = X_sparse.toarray().astype(np.float32)
    df_obj = df_obj.reset_index(drop=True)
    df_obj["features"] = list(dense)
    df_obj["y_scaled"] = list(y_arr.astype(np.float32))
    return df_obj

train_df = _attach_features_and_targets(train_df, X_train, y_train)
val_df = _attach_features_and_targets(val_df, X_val, y_val)
future_test_df = _attach_features_and_targets(future_test_df, X_future, y_future)

from models.power_gnn import PowerGNN

model = PowerGNN(len(feature_cols), hidden=args.hidden, dropout=args.dropout,
                 use_batchnorm=args.use_batchnorm).to(DEVICE)
optimizer = Adam(model.parameters(), lr=args.learning_rate, weight_decay=args.weight_decay)

# ─────────────────────────────────────────────────────────────────────────────
# 6 – Training loop with early stopping
# ─────────────────────────────────────────────────────────────────────────────

criterion = nn.MSELoss()
optimizer = Adam(model.parameters(), lr=args.learning_rate, weight_decay=args.weight_decay)

print("▶ Training …")
patience_ctr, best_val = 0, float("inf")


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
    print(f"Preditions mean and sigma: {pred.mean().item():.2f} ± {pred.std().item():.2f}")
    # inverse-transform to real Watts
    pred_w = pred.view(-1).detach().cpu().numpy() * scale + mean
    target_w = target.view(-1).detach().cpu().numpy() * scale + mean

    print(f"Predictions: min={pred_w.min():.1f}W, max={pred_w.max():.1f}W")
    print(f"Targets:     min={target_w.min():.1f}W, max={target_w.max():.1f}W")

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
            # print(pred_w[mask].shape, target_w[mask].shape)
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
    return group_rmse_scale(pred, target, 1, 1, bin_edges=[0, 0.33, 0.67])


def make_graph_from_block(block_df, k_knn):
    """
    block_df must contain:
        - 'features'  : np.ndarray shape (n_nodes, n_feats)
        - 'y_scaled'  : np.ndarray shape (n_nodes, 1)  (or a scalar per row)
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
    turns each chunk into a graph.  Called once **at the start of every epoch**.
    """
    indices = np.random.permutation(len(df))
    graphs = []
    for start in range(0, len(indices), batch_nodes):
        block_idx = indices[start:start + batch_nodes]
        block_df = df.iloc[block_idx]
        graphs.append(make_graph_from_block(block_df, k_knn))
    return graphs


for epoch in range(1, args.epochs + 1):
    # Build fresh graphs for this epoch
    train_graphs = build_epoch_graphs(train_df, batch_nodes=args.batch_nodes, k_knn=args.k_knn)
    val_graphs = build_epoch_graphs(val_df, batch_nodes=args.batch_nodes, k_knn=args.k_knn)
    
    train_loader = DataLoader(train_graphs, batch_size=args.batch_size, shuffle=True, num_workers=0)
    val_loader = DataLoader(val_graphs, batch_size=args.batch_size, shuffle=False, num_workers=0)
    
    model.train()
    tr_se, tr_n = 0.0, 0
    for g in train_loader:
        g = g.to(DEVICE)
        optimizer.zero_grad()
        pred = model(g)
        mse = criterion(pred, g.y)
        mse.backward()
        optimizer.step()
        tr_se += mse.item() * g.num_nodes
        tr_n  += g.num_nodes

    rmse_tr = math.sqrt(tr_se / tr_n) * target_scaler.scale_[0]

    # -------- validation ------------------------------------------
    model.eval()
    val_se, val_n = 0.0, 0
    all_pred, all_true = [], []
    with torch.no_grad():
        for g in val_loader:
            g = g.to(DEVICE)
            out = model(g)
            all_pred.append(out.cpu())
            all_true.append(g.y.cpu())
            mse = criterion(out, g.y)
            val_se += mse.item() * g.num_nodes
            val_n  += g.num_nodes

    preds = torch.cat(all_pred, dim=0)
    trues = torch.cat(all_true, dim=0)

    rmse_val = math.sqrt(val_se / val_n) * target_scaler.scale_[0]
    group_rmses = group_rmse(preds, trues, target_scaler.scale_[0], target_scaler.mean_[0], bin_edges=[0, 550, 750])

    # -------- logging / early-stop --------------------------------
    group_rmses_str = "  ".join(
        f"{label}={rmse:.3f}W" for label, rmse in group_rmses.items())
    print(f"Epoch {epoch:03d}  "
          f"RMSE_train={rmse_tr:8.3f} W  "
          f"RMSE_val={rmse_val:8.3f} W  {group_rmses_str}")

    # Early stopping
    if rmse_val < best_val:
        best_val = rmse_val
        patience_ctr = 0
        torch.save(model.state_dict(), "best_gnn.pt")
    else:
        patience_ctr += 1
        if patience_ctr > args.patience:
            print(f"⏹️  Early stopping triggered at epoch {epoch}.")
            break

# ─────────────────────────────────────────────────────────────────────────────
# 7 – Load best model and evaluate on test set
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
        mse = criterion(out, g.y)
        test_se += mse.item() * g.num_nodes
        test_n += g.num_nodes

test_preds = torch.cat(all_test_pred, dim=0)
test_trues = torch.cat(all_test_true, dim=0)

# Compute test metrics
test_rmse = math.sqrt(test_se / test_n) * target_scaler.scale_[0]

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
print(f"  • Predictions: min={test_pred_w.min():.1f}W, max={test_pred_w.max():.1f}W, mean={test_pred_w.mean():.1f}W")
print(f"  • Targets:     min={test_target_w.min():.1f}W, max={test_target_w.max():.1f}W, mean={test_target_w.mean():.1f}W")

# Group-wise evaluation
print(f"\nGroup-wise RMSE (power ranges):")
test_group_rmses = group_rmse(test_preds, test_trues, target_scaler.scale_[0], target_scaler.mean_[0], bin_edges=[0, 550, 750])
for label, rmse_val in test_group_rmses.items():
    print(f"  • {label}: {rmse_val:.3f} W")

print(f"{'='*70}\n")

# Save test results to CSV
test_results_df = pd.DataFrame({
    'predicted_power_w': test_pred_w,
    'actual_power_w': test_target_w,
    'error_w': test_pred_w - test_target_w,
    'abs_error_w': np.abs(test_pred_w - test_target_w),
    'percent_error': np.abs((test_pred_w - test_target_w) / test_target_w) * 100
})
test_results_df.to_csv("test_predictions.csv", index=False)
print(f"✅ Test predictions saved to test_predictions.csv")

# ─────────────────────────────────────────────────────────────────────────────
# 8 – Save artefact bundle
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
# 9 – Convenience: lightweight inference API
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
