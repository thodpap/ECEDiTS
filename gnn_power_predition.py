# ------------------------------------------------------------
# gnn_power_prediction.py
# ------------------------------------------------------------
"""
Train the power-prediction GNN used in
"Power-Aware Scheduling for Multi-Center HPC Electricity Cost Optimization"

Run:
    python gnn_power_prediction.py --csv datasets/job_table.csv
"""

import argparse, os, json, math
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.preprocessing import StandardScaler, LabelEncoder
import re
from torch import nn
import torch
import torch.nn.functional as F
from torch.optim import Adam
from torch_geometric.nn import GCNConv
from torch_geometric.utils import add_self_loops
from torch_geometric.data import Data, DataLoader
from sklearn.neighbors import NearestNeighbors
from typing import Dict
pd.set_option('display.max_columns', None)
# ---------------------------------------------------------------------
# 1. CLI & constants
# ---------------------------------------------------------------------
parser = argparse.ArgumentParser()
parser.add_argument("--csv", required=True, help="CSV with job traces")
parser.add_argument("--batch_nodes", type=int, default=2048)
parser.add_argument("--epochs", type=int, default=300)
parser.add_argument("--learning_rate", type=float, default=1e-2)
parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
args = parser.parse_args()

DEVICE = torch.device(args.device)

FEATURE_COLS = [
    "num_nodes_alloc",      # node_count
    "cores_per_task",
    "num_cores_alloc",      # approx cores_per_node
    "shared",
    "priority",
    "mem_req",
    "run_time",
    "partition",            # proxy for job type
]
TARGET_RAW  = "node_power_consumption"   # the total power column

# ---------------------------------------------------------------------
# 2. Load & clean data
# ---------------------------------------------------------------------
print("▶ Loading", args.csv)
df = pd.read_csv(args.csv)
print(df.head(1))
print("Columns:", df.columns.tolist()[:15], "...")

def power_consumption_chart(df, samples=5):
    # Randomly select 7 jobs from the dataset
    selected_df = df.sample(n=samples, random_state=123)

    # Plot their actual power usage over time based on the stringified list
    plt.figure(figsize=(12, 6))

    for idx, row in selected_df.iterrows():
        job_str = row["node_power_consumption"]
        job_power = np.fromstring(re.sub(r"[\[\],]", " ", job_str), sep=" ")
        # Calculate time difference in seconds and minutes
        start_time = pd.to_datetime(row["start_time"])
        end_time = pd.to_datetime(row["end_time"])
        time_diff_seconds = (end_time - start_time).total_seconds()
        time_diff_minutes = time_diff_seconds / 60
        print(f"Job {idx}: run_time={row['run_time']}, duration={time_diff_seconds:.1f}s ({time_diff_minutes:.1f}min), len(node_power_consumption)={len(job_str)}")
        plt.plot(range(len(job_power)), job_power, label=f"Job {idx}")

    plt.title("Power Consumption Over Time for 7 Random Jobs")
    plt.xlabel("Time (seconds)")
    plt.ylabel("Power (W)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()

# power_consumption_chart(df)

# —––––– 2.1  Parse / reduce list-style power entries
def reduce_power_list(s):
    import re
    if isinstance(s, str) and s.startswith("["):
        vals = np.fromstring(re.sub(r"[\[\],]", " ", s), sep=" ")
        return np.nan if vals.size == 0 else float(np.mean(vals))
    return np.nan if pd.isna(s) else float(s)

df[TARGET_RAW] = df[TARGET_RAW].apply(reduce_power_list)

# Keep only complete rows
df = df[FEATURE_COLS + [TARGET_RAW]].dropna()

# —––––– 2.2  Build *per-node* target & clip outliers
df["power_per_node_w"] = (
    df[TARGET_RAW] / df["num_nodes_alloc"].clip(lower=1)
).astype(np.float32)

lo, hi = df["power_per_node_w"].quantile([0.005, 0.995])
df = df[df["power_per_node_w"].between(lo, hi)]
TARGET_COL = "power_per_node_w"

print("\nTarget stats (W):", df[TARGET_COL].describe()[["min", "mean", "max"]])

# ---------------------------------------------------------------------
# 3. Encode & scale features
# ---------------------------------------------------------------------
NUMERIC_COLS = ["num_nodes_alloc", "cores_per_task", "num_cores_alloc",
                 "mem_req", "run_time"]
CATEGORICAL_COLS = ["shared", "priority", "partition"]

print(df[FEATURE_COLS].head())
print(df[TARGET_COL].head())

scaler = StandardScaler()
target_scaler = StandardScaler()

df[NUMERIC_COLS] = scaler.fit_transform(df[NUMERIC_COLS])
df[TARGET_COL] = target_scaler.fit_transform(df[[TARGET_COL]])

encoders: Dict[str, LabelEncoder] = {}
for col in CATEGORICAL_COLS:
    le = LabelEncoder()
    df[col] = le.fit_transform(df[col].astype(str))
    encoders[col] = le

print("Median nodes_alloc:", df.num_nodes_alloc.median())
print("Median W / node :", (df[TARGET_RAW] /
                             df.num_nodes_alloc.clip(lower=1)).median())

print(df.head())

X_all = torch.tensor(df[FEATURE_COLS].values, dtype=torch.float32)
y_all = torch.tensor(df[TARGET_COL].values, dtype=torch.float32).view(-1, 1)

print(y_all)

# ---------------------------------------------------------------------
# 4. Train / val split – random 30 % block (paper §5.1)
# ---------------------------------------------------------------------
train_val_idx = np.random.RandomState(42).choice(
    np.arange(len(df)), size=int(len(df) * 0.30), replace=False
)
tv_mask = np.zeros(len(df), dtype=bool)
tv_mask[train_val_idx] = True

idx_train, idx_val = np.split(
    np.random.permutation(train_val_idx),
    [int(train_val_idx.size * 0.8)]
)

# ---------------------------------------------------------------------
# 5. Graph helper
# ---------------------------------------------------------------------
def make_graph(x: torch.Tensor, y: torch.Tensor, k: int = 5) -> Data:
    n = x.size(0)
    if n == 1:                       # singleton graph
        return Data(x=x, y=y, edge_index=torch.empty((2, 0), dtype=torch.long))

    k = min(k, n - 1)
    nbrs = NearestNeighbors(n_neighbors=k + 1).fit(x)
    _, idx = nbrs.kneighbors(x)

    row = np.repeat(np.arange(n), k)
    col = idx[:, 1:].reshape(-1)
    edge_index = torch.tensor([row, col], dtype=torch.long)
    edge_index, _ = add_self_loops(edge_index, num_nodes=n)
    return Data(x=x, y=y, edge_index=edge_index)

def build_graph_list(X_block, y_block):
    graphs = []
    for start in range(0, X_block.size(0), args.batch_nodes):
        graphs.append(
            make_graph(
                X_block[start:start + args.batch_nodes],
                y_block[start:start + args.batch_nodes],
                k=5
            )
        )
    return graphs

train_loader = DataLoader(build_graph_list(X_all[idx_train], y_all[idx_train]),
                          batch_size=16, shuffle=True)
val_loader   = DataLoader(build_graph_list(X_all[idx_val],   y_all[idx_val]),
                          batch_size=16, shuffle=False)

# ---------------------------------------------------------------------
# 6. Model definition (Table-1 faithful)
# ---------------------------------------------------------------------
class PowerGNN(nn.Module):
    def __init__(self, in_feats: int = 8):
        super().__init__()
        self.embed = nn.Sequential(
            nn.Linear(in_feats, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            # nn.Dropout(0.3),
        )
        self.gcn1 = GCNConv(128, 128)
        self.bn1  = nn.BatchNorm1d(128)
        self.gcn2 = GCNConv(128, 128)
        self.bn2  = nn.BatchNorm1d(128)
        self.fc   = nn.Sequential(
            nn.Linear(128, 64),
            nn.ReLU(),
            # nn.Dropout(0.3),
            nn.Linear(64, 1)
        )

    def forward(self, data: Data):
        x = self.embed(data.x)
        x1 = torch.relu(self.gcn1(x, data.edge_index))
        x1 = self.bn1(x1)
        x2 = torch.relu(self.gcn2(x1, data.edge_index))
        x2 = self.bn2(x2)
        x  = x1 + x2                       # residual
        return self.fc(x)

# class PowerGNN(torch.nn.Module):
#     def __init__(self, in_feats, hidden_feats=128):
#         super().__init__()
#         self.conv1 = GCNConv(in_feats, hidden_feats)
#         self.bn1 = nn.BatchNorm1d(hidden_feats)
#         self.conv2 = GCNConv(hidden_feats, hidden_feats)
#         self.bn2 = nn.BatchNorm1d(hidden_feats)
#         self.fc_out = nn.Linear(hidden_feats, 1)
#     def forward(self, data: Data):
#         x = data.x
#         # x: [num_nodes, in_feats]
#         x = F.relu(self.bn1(self.conv1(x, data.edge_index)))
#         x_res = x  # keep residual
#         x = F.relu(self.bn2(self.conv2(x, data.edge_index)))
#         x = x + x_res  # add residual connection
#         x = self.fc_out(x)  # linear to scalar
#         return x


model = PowerGNN(len(FEATURE_COLS)).to(DEVICE)
criterion = nn.MSELoss()                 # averaged by PyTorch
# criterion = nn.SmoothL1Loss(beta=1.0)      # aka Huber, delta=1kW
optimizer = Adam(model.parameters(), lr=args.learning_rate, weight_decay=1e-5)

# ---------------------------------------------------------------------
# 7. Training loop
# ---------------------------------------------------------------------
best_val, patience, patience_ctr = float("inf"), 15, 0

YW_SCALE = float(target_scaler.scale_[0])
YW_MEAN  = float(target_scaler.mean_[0])
def unscale(t):               # helper
    return t * YW_SCALE + YW_MEAN


print("\n▶ Training …")
for epoch in range(1, args.epochs + 1):
    # ----- Train -----
    model.train(); tr_se, tr_n = 0.0, 0; running_loss, running_count = 0.0, 0
    for g in train_loader:
        g = g.to(DEVICE)
        optimizer.zero_grad()
        pred = model(g)
        mse  = criterion(pred, g.y)
        mse.backward()
        optimizer.step()
        running_loss += mse.item()
        running_count += 1
        tr_se += mse.item() * g.num_nodes   # sum of squared-errors
        tr_n  += g.num_nodes

    rmse_tr = math.sqrt(tr_se / tr_n) * YW_SCALE      # now in watts
    
    # ----- Validate -----
    model.eval(); val_se, val_n = 0.0, 0
    with torch.no_grad():
        for g in val_loader:
            g = g.to(DEVICE)
            mse = criterion(model(g), g.y)
            val_se += mse.item() * g.num_nodes
            val_n  += g.num_nodes
    rmse_val = math.sqrt(val_se / val_n) * YW_SCALE   # watts

    print(f"Epoch {epoch:03d}  RMSE_train={rmse_tr:7.3f}W  "
          f"RMSE_val={rmse_val:7.3f}W")

    # ----- Early stopping -----
    if rmse_val < best_val - 1e-3:
        best_val = rmse_val
        patience_ctr = 0
        torch.save(model.state_dict(), "best_gnn.pt")
    else:
        patience_ctr += 1
        # if patience_ctr >= patience:
        #     print("Early stop @ epoch", epoch)
        #     break

# ---------------------------------------------------------------------
# 8. Save artefacts
# ---------------------------------------------------------------------
torch.save(
    dict(model_state_dict=model.state_dict(),
         scaler=scaler,
         encoders={k: v.classes_.tolist() for k, v in encoders.items()},
         feature_cols=FEATURE_COLS,
         target="power_per_node_w"),
    "gnn_power_predictor.pth",
)
print("\n✅  GNN + preprocessors saved → gnn_power_predictor.pth")

# ---------------------------------------------------------------------
# 9. Inference helper (simple demo)
# ---------------------------------------------------------------------
def predict_power(job_dict: Dict):
    """
    job_dict: keys must superset FEATURE_COLS
    returns predicted per-node power in W (float)
    """
    with torch.no_grad():
        # 9.1  rebuild encoders & scaler
        ckpt = torch.load("gnn_power_predictor.pth", map_location=DEVICE)
        scaler = ckpt["scaler"]
        enc_to_idx = {c: {v: i for i, v in enumerate(classes)}
                      for c, classes in ckpt["encoders"].items()}

        # 9.2  vectorise
        row = []
        for col in FEATURE_COLS:
            if col in enc_to_idx:          # categorical
                row.append(enc_to_idx[col][str(job_dict[col])])
            else:                          # numeric
                row.append(job_dict[col])
        row = np.array(row).reshape(1, -1)
        row[:, :len(NUMERIC_COLS)] = scaler.transform(row[:, :len(NUMERIC_COLS)])

        x = torch.tensor(row, dtype=torch.float32, device=DEVICE)

        # 9.3  tiny 1-node graph
        g = Data(x=x, y=torch.zeros((1, 1), device=DEVICE),
                 edge_index=torch.empty((2, 0), dtype=torch.long, device=DEVICE))
        mdl = PowerGNN(len(FEATURE_COLS)).to(DEVICE)
        mdl.load_state_dict(ckpt["model_state_dict"])
        mdl.eval()

        return float(mdl(g).cpu().item())

# Example usage
demo_job = {col: df.iloc[0][col] for col in FEATURE_COLS}
print(demo_job)
print("Predicted W:", predict_power(demo_job))
print("Actual Power:", df.iloc[0][TARGET_COL])