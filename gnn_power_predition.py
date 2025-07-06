# ---------------------------------------------
# gnn_power_prediction.py
# ---------------------------------------------
import os
import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.model_selection import train_test_split
from sklearn.neighbors import NearestNeighbors
import torch
from torch import nn
from torch.optim import Adam
from torch_geometric.data import Data, DataLoader
from torch_geometric.nn import GCNConv
from tqdm import tqdm

# ---------- 1. LOAD DATA ----------
DATA_PATH = "datasets/job_table.csv"
df = pd.read_csv(DATA_PATH)

print(df.columns.tolist())          # what columns did pandas actually read?
print(df.head(3))                   # sanity-check the first few rows

# ---------- 2. KEEP RELEVANT COLUMNS ----------
feature_cols = [
    "num_nodes_alloc",         # replacing node_count
    "cores_per_task",          # stays the same
    "num_cores_alloc",         # replacing cores_per_node (approx)
    "shared",                  # replacing shared_flag
    "priority",                # stays the same
    "mem_req",                 # replacing memory_req_mb
    "run_time",                # replacing runtime_estimate_min
    "partition",               # replacing job_type (proxy for job type)
]
target_col = "node_power_consumption"  # assuming this is the total per-node power target


df = df[feature_cols + [target_col]].dropna()

# ---------- 3–5. ENCODE / SCALE ----------
numeric_cols = [
    "num_nodes_alloc",
    "cores_per_task",
    "num_cores_alloc",
    "mem_req",
    "run_time"
]

categorical_cols = [
    "shared",
    "priority",
    "partition"
]

scaler = StandardScaler()
df[numeric_cols] = scaler.fit_transform(df[numeric_cols])

encoders = {}
for col in categorical_cols:
    le = LabelEncoder()
    df[col] = le.fit_transform(df[col].astype(str))
    encoders[col] = le


print(df[target_col].dtype)
print(df[target_col].head())
before = len(df)
def reduce_power_list(s):
    import re
    try:
        if isinstance(s, str):
            s = s.strip().replace("\n", "")
            if s.startswith("[") and s.endswith("]"):
                values_str = s[1:-1].strip()
                if not values_str:
                    return np.nan
                # Check if it only contains numbers and spaces
                if not re.match(r'^[-0-9.\s]+$', values_str):
                    return np.nan
                values = np.fromstring(values_str, sep=" ")
                return np.mean(values) if values.size > 0 else np.nan
        elif isinstance(s, (int, float)):
            return float(s)
        return np.nan
    except Exception:
        return np.nan

df[target_col] = df[target_col].apply(reduce_power_list)
df = df.dropna(subset=[target_col])
after = len(df)
print(f"Dropped {before - after} rows due to invalid '{target_col}'")


print("Target stats (kW)  –  min / mean / max")
print(df[target_col].min(), df[target_col].mean(), df[target_col].max())

# raise "STOP"

# Final feature tensor
X = torch.tensor(df[feature_cols].values, dtype=torch.float32)
y = torch.tensor(df[target_col].values, dtype=torch.float32).view(-1, 1)

# ---------- 6–7.  TIME-PRESERVING SPLIT ----------
rows_30 = int(len(df) * 0.30)
X_tv, y_tv = X[:rows_30], y[:rows_30]

idx_train, idx_val = train_test_split(
    np.arange(X_tv.size(0)),
    test_size=0.20,
    shuffle=False   # keep chronology
)

# ---------- GRAPH BUILDER ----------
def make_graph(x_batch: torch.Tensor,
               y_batch: torch.Tensor,
               k: int = 5) -> Data:
    """Return a k-NN graph for the given mini-batch."""
    n = x_batch.size(0)
    k = min(k, n - 1)          # ⚠️ safety: k ≤ n-1
    if k < 1:                  # single node → no edges
        edge_index = torch.empty((2, 0), dtype=torch.long)
        return Data(x=x_batch, y=y_batch, edge_index=edge_index)

    nbrs = NearestNeighbors(n_neighbors=k + 1).fit(x_batch)
    _, indices = nbrs.kneighbors(x_batch)

    row_idx = np.repeat(np.arange(n), k)
    col_idx = indices[:, 1:].reshape(-1)      # drop self-loop
    edge_index = torch.tensor([row_idx, col_idx], dtype=torch.long)

    return Data(x=x_batch, y=y_batch, edge_index=edge_index)

# ---------- BUILD TRAIN / VAL GRAPHS SEPARATELY ----------
graph_train = make_graph(X_tv[idx_train], y_tv[idx_train], k=5)
graph_val   = make_graph(X_tv[idx_val],   y_tv[idx_val],   k=5)

train_loader = DataLoader([graph_train], batch_size=1, shuffle=False)
val_loader   = DataLoader([graph_val],   batch_size=1, shuffle=False)



# ---------- 8–10. DEFINE GNN ----------
class PowerGNN(nn.Module):
    def __init__(self, in_feats: int = 8):
        super().__init__()
        self.embed = nn.Sequential(
            nn.Linear(in_feats, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.Dropout(0.1),
        )
        self.gcn1 = GCNConv(128, 128)
        self.bn1  = nn.BatchNorm1d(128)
        self.gcn2 = GCNConv(128, 128)
        self.bn2  = nn.BatchNorm1d(128)
        self.fc   = nn.Sequential(
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Dropout(0.1),
            nn.Linear(64, 1)
        )

    def forward(self, data: Data):
        x, edge_index = data.x, data.edge_index
        x = self.embed(x)
        x = self.bn1(torch.relu(self.gcn1(x, edge_index)))
        x = self.bn2(torch.relu(self.gcn2(x, edge_index)))  # residual not crucial here
        out = self.fc(x)
        return out

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model  = PowerGNN(in_feats=len(feature_cols)).to(device)
criterion = nn.MSELoss()
optimizer = Adam(model.parameters(), lr=1e-3)

# ---------- 11. TRAIN LOOP ----------
best_val = float("inf")
patience, patience_ctr = 15, 0

for epoch in range(1, 301):
    # --- train ---
    model.train()
    train_loss = 0.0
    for batch in train_loader:
        batch = batch.to(device)
        optimizer.zero_grad()
        pred = model(batch)
        loss = criterion(pred, batch.y)
        loss.backward()
        optimizer.step()
        train_loss += loss.item() * batch.num_nodes
    train_loss /= len(train_loader.dataset)

    # --- validate ---
    model.eval()
    val_loss = 0.0
    with torch.no_grad():
        for batch in val_loader:
            batch = batch.to(device)
            pred = model(batch)
            loss = criterion(pred, batch.y)
            val_loss += loss.item() * batch.num_nodes
    val_loss /= len(val_loader.dataset)

    print(f"Epoch {epoch:03d}: train={train_loss:.4f}  val={val_loss:.4f}")

    # early stopping
    if val_loss < best_val - 1e-4:
        best_val = val_loss
        patience_ctr = 0
        torch.save(model.state_dict(), "best_gnn.pt")
    else:
        patience_ctr += 1
        if patience_ctr >= patience:
            print("Early stopping triggered")
            break

# ---------- 12. SAVE ARTIFACTS ----------
torch.save(
    {
        "model_state_dict": model.state_dict(),
        "scaler": scaler,
        "encoders": encoders,
        "feature_cols": feature_cols,
    },
    "gnn_power_predictor.pth",
)
print("✅ Training complete – artifacts saved to gnn_power_predictor.pth")
