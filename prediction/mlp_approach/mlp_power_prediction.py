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
```bash
python mlp_power_prediction.py \
    --csv ../datasets/job_table.csv \
    --hidden 256 --dropout 0.05 --use_batchnorm --patience 5
```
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
parser.add_argument("--hidden", type=int, default=128, help="MLP hidden width")
parser.add_argument("--dropout", type=float, default=0.15, help="dropout prob (0 = off)")
parser.add_argument("--use_batchnorm", action="store_true", help="insert BatchNorm layers")
parser.add_argument("--epochs", type=int, default=300)
parser.add_argument("--cut", type=float, default=0.5, help="We are splitting into cut and (1-cut) the dataset. We train on the cut part")
parser.add_argument("--patience", type=int, default=5, help="early‑stopping patience (epochs)")
parser.add_argument("--batch_size", type=int, default=1024)
parser.add_argument("--learning_rate", type=float, default=1e-4)
parser.add_argument("--weight_decay", type=float, default=1e-4, help="L2 regularization")
parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
parser.add_argument("--validation_split", type=float, default=0.3, help="We are splitting into cut and (1-cut) the dataset that remains after i have set the future dataset. We train on the cut part")
parser.add_argument("--balanced_sampling", type=str_to_bool, default=False, help="Enable balanced sampling: True/False to get equal rows from each 1000W power range")

args = parser.parse_args()

DEVICE = torch.device(args.device)

# -----------------------------------------------------------------------------
# 2 – Data loading & preprocessing (delegated to helper)
# -----------------------------------------------------------------------------
print(f"▶ Loading {args.csv}")
from dataset_transformation import parse_dataset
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

train_loader = DataLoader(JobDataset(X_train, y_train), batch_size=args.batch_size, shuffle=True)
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
