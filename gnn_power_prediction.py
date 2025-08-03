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
        --csv datasets/job_table.csv \
        --model gnn            # or mlp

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
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from torch.optim import Adam
from torch_geometric.data import Data
from torch_geometric.loader import DataLoader
from torch_geometric.nn import GCNConv, global_mean_pool, BatchNorm
from torch_geometric.utils import add_self_loops
from sklearn.neighbors import NearestNeighbors

pd.set_option("display.max_columns", None)

# ---------------------------------------------------------------------
# 1 – CLI & constants
# ---------------------------------------------------------------------
parser = argparse.ArgumentParser()
parser.add_argument("--csv", required=True, help="CSV with job traces")
parser.add_argument("--batch_nodes", type=int, default=2048, help="how many graph nodes per PyG mini-graph")
parser.add_argument("--model", choices=["gnn", "mlp"], default="gnn", help="model backbone to use")
parser.add_argument("--hidden", type=int, default=128, help="hidden feature width")
parser.add_argument("--dropout", type=float, default=0.3, help="dropout probability (0 = off)")
parser.add_argument("--use_batchnorm", action="store_true", help="add BatchNorm layers – off by default")
parser.add_argument("--epochs", type=int, default=300)
parser.add_argument("--k_knn", type=int, default=5, help="This is the value for k-nn neighbors")
parser.add_argument("--cut", type=float, default=0.3, help="We are splitting into cut and (1-cut) the dataset. We train on the cut part")
parser.add_argument("--validation_split", type=float, default=0.2, help="We are splitting into cut and (1-cut) the dataset. We train on the cut part")
parser.add_argument("--batch_size", type=int, default=16)
parser.add_argument("--learning_rate", type=float, default=1e-4)
parser.add_argument("--weight_decay", type=float, default=1e-3)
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

required_cols = set(NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"])
missing = required_cols.difference(df.columns)
if missing:
    raise ValueError(f"CSV is missing required columns: {sorted(missing)}")

# 2.1  Reduce the (possibly stringified list) power column to mean power --------

def _reduce_power(x: str | float | int) -> float:
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(np.mean(vals))
    return np.nan if pd.isna(x) else float(x)

print("  ∅ Reducing raw power column …")
df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)

# Keep only fully-populated rows ------------------------------------------------
df = df.dropna(subset=NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"])

# 2.2  Compute *per-node* power & clip extreme outliers ------------------------
df[target_col] = df[TARGET_RAW] / df["num_nodes_alloc"].clip(lower=1)
lo, hi = df[target_col].quantile([0.005, 0.995])
df = df[df[target_col].between(lo, hi)]

print("Target watts stats:")
print(df[target_col].describe()[["min", "mean", "max"]])

# ---------------------------------------------------------------------
# 3 – Time-ordered split (first 30 % ⇒ train/val) ------------------------------
# ---------------------------------------------------------------------
print("  ∅ Time-ordering by start_time …")
df["start_time"] = pd.to_datetime(df["start_time"])
df = df.sort_values("start_time").reset_index(drop=True)

n_total = len(df)
cut_30 = int(args.cut * n_total)
train_val_df = df.iloc[:cut_30].reset_index(drop=True)
future_test_df = df.iloc[cut_30:].reset_index(drop=True)  # untouched by training

n_train = int((1 - args.validation_split) * len(train_val_df))
train_df = train_val_df.iloc[:n_train]
val_df   = train_val_df.iloc[n_train:]

print(f"Rows  total={n_total}  train={len(train_df)}  val={len(val_df)}  "
      f"future-test={len(future_test_df)}")

# ---------------------------------------------------------------------
# 4 – Encode features (One-Hot + StandardScaler) -------------------------------
# ---------------------------------------------------------------------
print("  ∅ Fitting feature transformers …")
scaler = StandardScaler()
scaler.fit(train_df[NUMERIC_COLS])

# OneHotEncoder is *fitted on train* only -> prevents information leak ----------
ohe = OneHotEncoder(sparse_output=False, handle_unknown="ignore", dtype=np.float32)
ohe.fit(train_df[CATEGORICAL_COLS].astype(str))

all_ohe_cols: List[str] = ohe.get_feature_names_out(CATEGORICAL_COLS).tolist()
feature_cols: List[str] = NUMERIC_COLS + all_ohe_cols


def transform_block(block: pd.DataFrame) -> torch.Tensor:
    """Return a *float32* tensor with scaled/encoded features."""
    num = scaler.transform(block[NUMERIC_COLS])
    cat = ohe.transform(block[CATEGORICAL_COLS].astype(str))
    feats = np.hstack([num, cat]).astype(np.float32)
    return torch.tensor(feats, dtype=torch.float32)


def transform_target(block: pd.DataFrame) -> torch.Tensor:
    tgt = block[[target_col]].values.astype(np.float32)
    tgt = (tgt - tgt.mean()) / tgt.std()   # cheap standardisation
    return torch.tensor(tgt, dtype=torch.float32)

# Fit a *target* StandardScaler for proper inverse-transform during inference ---
target_scaler = StandardScaler()
target_scaler.fit(train_df[[target_col]])

# ---------------------------------------------------------------------
# 5 – Graph helpers -------------------------------------------------------------
# ---------------------------------------------------------------------

def make_graph(x: torch.Tensor, y: torch.Tensor, k: int = 5) -> Data:
    """k-NN graph (undirected, self-loops)."""
    n = x.size(0)
    if n == 1:
        return Data(x=x, y=y, edge_index=torch.empty((2, 0), dtype=torch.long))

    k = min(k, n - 1)
    nbrs = NearestNeighbors(n_neighbors=k + 1, metric="euclidean").fit(x)
    _, idx = nbrs.kneighbors(x)

    row = np.repeat(np.arange(n), k)
    col = idx[:, 1:].reshape(-1)
    edge_index = torch.tensor(np.array([row, col]), dtype=torch.long)
    edge_index, _ = add_self_loops(edge_index, num_nodes=n)
    return Data(x=x, y=y, edge_index=edge_index)


def build_graph_list(block_df: pd.DataFrame, k: int = 5) -> List[Data]:
    X_block = transform_block(block_df)
    y_block = torch.tensor(target_scaler.transform(block_df[[target_col]]),
                           dtype=torch.float32)
    graphs: List[Data] = []
    for start in range(0, len(block_df), args.batch_nodes):
        g = make_graph(
            X_block[start:start + args.batch_nodes],
            y_block[start:start + args.batch_nodes],
            k=k
        )
        graphs.append(g)
    return graphs

print("▶ Building train & val loaders …")
train_loader = DataLoader(build_graph_list(train_df, k=args.k_knn), batch_size=args.batch_size, shuffle=True, num_workers=6)
val_loader   = DataLoader(build_graph_list(val_df, k=args.k_knn),   batch_size=args.batch_size, shuffle=False, num_workers=6)

# ---------------------------------------------------------------------
# 6 – Model definitions ---------------------------------------------------------
# ---------------------------------------------------------------------
# Pick backbone ----------------------------------------------------------------
if args.model == "gnn":
    from models.power_gnn import PowerGNN
    ModelCls = PowerGNN
else:
    from models.power_mlp import PowerMLP
    ModelCls = PowerMLP

from models.grouped_loss import GroupedLoss

model = ModelCls(len(feature_cols), hidden=args.hidden, dropout=args.dropout,
                 use_batchnorm=args.use_batchnorm).to(DEVICE)

criterion = GroupedLoss(
    scaler=target_scaler, 
    weights=(100.0, 2.0, 1.0),
    powers=(4, 3, 2)
)
optimizer = Adam(model.parameters(), lr=args.learning_rate, weight_decay=args.weight_decay)

# ---------------------------------------------------------------------
# 7 – Training loop with early stopping ----------------------------------------
# ---------------------------------------------------------------------
print("▶ Training …")
patience, patience_ctr, best_val = 15, 0, float("inf")


def group_rmse(pred: torch.Tensor, target: torch.Tensor, scale: float, mean: float, n_bins: int = 3) -> dict:
    """
    Compute RMSE in real-world units (Watts) per group of true target values.
    Bins are computed automatically based on target range.

    Args:
        pred: Predictions (torch.Tensor).
        target: Ground truth values (torch.Tensor).
        scale: Scaling factor to revert normalization.
        mean: Mean to revert normalization.
        n_bins: Number of bins to create (default=5).

    Returns:
        dict: RMSE per bin label.
    """
    # Flatten, move to CPU, inverse-transform
    pred = pred.view(-1).detach().cpu().numpy() * scale + mean
    target = target.view(-1).detach().cpu().numpy() * scale + mean
    
    print(f"Predictions: min={pred.min():.1f}W, max={pred.max():.1f}W")

    # Compute bin edges (including last inf)
    min_val, max_val = np.min(target), np.max(target)
    bins = np.linspace(min_val, max_val, n_bins)
    bins = np.append(bins, [float("inf")])  # ensure last bin is open-ended

    results = {}
    for i in range(len(bins) - 1):
        low, high = bins[i], bins[i + 1]
        mask = (target >= low) & (target < high)
        n = mask.sum()
        if n == 0:
            rmse = float('nan')
        else:
            rmse = math.sqrt(np.mean((pred[mask] - target[mask]) ** 2))

        label = f"{int(low)}-{int(high)}W" if high != float("inf") else f"{int(low)}-infW"
        results[label] = rmse

    return results


for epoch in range(1, args.epochs + 1):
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
        tr_n += g.num_nodes

    rmse_tr = math.sqrt(tr_se / tr_n) * target_scaler.scale_[0] + target_scaler.mean_[0]

    # --------- validation ----------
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
            val_n += g.num_nodes

    # Concatenate all predictions and targets
    preds = torch.cat(all_pred, dim=0)
    trues = torch.cat(all_true, dim=0)

    trues_watt = trues.numpy().flatten() * target_scaler.scale_[0] + target_scaler.mean_[0] + target_scaler.mean_[0]
    print("Min:", trues_watt.min())
    print("Max:", trues_watt.max())
    print("Percentiles:", np.percentile(trues_watt, [0, 25, 50, 75, 90, 100]))

    rmse_val = math.sqrt(val_se / val_n) * target_scaler.scale_[0] + target_scaler.mean_[0]

    
    group_rmses = group_rmse(preds, trues, target_scaler.scale_[0], target_scaler.mean_[0])
    
    # Logging
    group_rmses_str = "  ".join([f"{label}={rmse:.3f}W" for label, rmse in group_rmses.items()])
    print(f"Epoch {epoch:03d}  RMSE_train={rmse_tr:8.3f} W  "
          f"RMSE_val={rmse_val:8.3f} W  {group_rmses_str}")

# ---------------------------------------------------------------------
# 8 – Save artefact bundle ------------------------------------------------------
# ---------------------------------------------------------------------
print("  ∅ Saving final bundle …")

bundle = {
    "model_state_dict": torch.load("best_gnn.pt", map_location="cpu"),
    "feature_cols": feature_cols,
    "numeric_means": scaler.mean_.tolist(),
    "numeric_scales": scaler.scale_.tolist(),
    "ohe_columns": all_ohe_cols,
    "categorical_cols": CATEGORICAL_COLS,
    "target_mean": float(target_scaler.mean_[0]),
    "target_scale": float(target_scaler.scale_[0]),
    "model_type": args.model,
    "hidden": args.hidden,
    "dropout": args.dropout,
    "use_batchnorm": args.use_batchnorm,
}

torch.save(bundle, "gnn_power_predictor.pth")
print("✅ Bundle saved → gnn_power_predictor.pth")

# ---------------------------------------------------------------------
# 9 – Convenience: lightweight inference API -----------------------------------
# ---------------------------------------------------------------------

def _load_bundle(path: str | Path):
    b = torch.load(path, map_location=DEVICE)
    mdl = ModelCls(len(b["feature_cols"]), hidden=b["hidden"],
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
    actual = demo_job[target_col]
    print("\nExample inference →  pred={:.1f} W   actual={:.1f} W".format(pred, actual))
