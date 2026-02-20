# ------------------ 0. Imports ------------------
import pandas as pd
import numpy as np
import re

import torch
from torch import nn
from torch.optim import Adam
from torch_geometric.nn import knn_graph, GCNConv, SAGEConv

from torch_geometric.data import Data
from torch_geometric.utils import to_undirected, add_self_loops

from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.impute import SimpleImputer
from sklearn.model_selection import train_test_split
from tqdm import trange

# ------------------ 1. Load & preprocess (your code, lightly wrapped) ----------
csv_path = "datasets/job_table.csv"
df = pd.read_csv(csv_path)

selected_features = [
    "num_nodes_alloc", "cores_per_task", "cores_allocated",
    "shared", "priority", "qos", "mem_alloc",
    "time_limit", "run_time"
]
X = df[selected_features].copy()

# a) numerical impute
num_cols = X.select_dtypes(include=["int64", "float64"]).columns
X[num_cols] = SimpleImputer(strategy="median").fit_transform(X[num_cols])

# b) label-encode categoricals
cat_cols = X.select_dtypes(include=["object"]).columns
for col in cat_cols:
    X[col] = LabelEncoder().fit_transform(X[col].fillna("NA"))

# c) standardise numerics (keep cat cols as small ints)
scaler_X = StandardScaler()
X[num_cols] = scaler_X.fit_transform(X[num_cols])

# ------------------ 2. Target parsing ------------------
def mean_power_from_string(s):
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

y = df["node_power_consumption"].apply(mean_power_from_string)

mask = ~y.isna()

# 1. Feature / target scaling ──────────────────────────────────────────────────
X = X.loc[mask].reset_index(drop=True)
y = y.loc[mask].reset_index(drop=True)

x_scaler = StandardScaler()
X_scaled  = x_scaler.fit_transform(X)

y_scaler = StandardScaler()
y_scaled = y_scaler.fit_transform(y.values.reshape(-1, 1)).flatten()

# 2. k-NN graph (on scaled features) ───────────────────────────────────────────
x_tensor   = torch.tensor(X_scaled, dtype=torch.float)
edge_index = knn_graph(x_tensor, k=10, loop=False)
edge_index = to_undirected(edge_index, num_nodes=x_tensor.size(0))
edge_index, _ = add_self_loops(edge_index)

# 3. Split indices & masks ─────────────────────────────────────────────────────
idx         = np.arange(len(X))
train_idx, tmp_idx = train_test_split(idx, test_size=0.2, random_state=42)
val_idx,   test_idx = train_test_split(tmp_idx, test_size=0.5, random_state=42)

def to_mask(index, size):
    mask = torch.zeros(size, dtype=torch.bool)
    mask[index] = True
    return mask

data = Data(
    x=x_tensor,
    edge_index=edge_index,
    y=torch.tensor(y_scaled, dtype=torch.float),
    train_mask=to_mask(train_idx, len(X)),
    val_mask  =to_mask(val_idx,   len(X)),
    test_mask =to_mask(test_idx,  len(X)),
)

# 4. GNN architecture ──────────────────────────────────────────────────────────
class PowerGraphSAGE(nn.Module):
    def __init__(self, in_dim, hidden=128, p_drop=0.2):
        super().__init__()
        self.input_fc = nn.Linear(in_dim, hidden)

        self.conv1 = SAGEConv(hidden, hidden)
        self.norm1 = nn.LayerNorm(hidden)
        self.conv2 = SAGEConv(hidden, hidden)
        self.norm2 = nn.LayerNorm(hidden)

        self.mlp = nn.Sequential(
            nn.Linear(hidden, hidden // 2),
            nn.ReLU(),
            nn.Dropout(p_drop),
            nn.Linear(hidden // 2, 1)
        )

    def forward(self, x, edge_index):
        h = torch.relu(self.input_fc(x))

        h1 = torch.relu(self.norm1(self.conv1(h, edge_index)))
        h2 = torch.relu(self.norm2(self.conv2(h1, edge_index)))
        h  = h1 + h2                       # residual

        return self.mlp(h).squeeze()

# 5. Training loop with early stopping ─────────────────────────────────────────
device   = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model    = PowerGraphSAGE(in_dim=X_scaled.shape[1]).to(device)
data     = data.to(device)

optimizer = Adam(model.parameters(), lr=1e-3, weight_decay=1e-5)  # NEW ✔
loss_fn   = nn.MSELoss()

best_val   = float("inf")
patience   = 20
pat_cnt    = 0
best_state = None

for epoch in trange(1, 501):
    # --- train ---
    model.train()
    optimizer.zero_grad()
    pred  = model(data.x, data.edge_index)
    loss  = loss_fn(pred[data.train_mask], data.y[data.train_mask])
    loss.backward()
    optimizer.step()

    # --- validate every epoch ---
    model.eval()
    with torch.no_grad():
        val_pred = model(data.x, data.edge_index)
        val_loss = loss_fn(val_pred[data.val_mask], data.y[data.val_mask]).item()

    if val_loss < best_val - 1e-4:          # significant improvement
        best_val   = val_loss
        best_state = model.state_dict()
        pat_cnt    = 0
    else:
        pat_cnt += 1

    if epoch % 20 == 0:
        print(f"Epoch {epoch:03d} | train MSE {loss.item():.4f} | val MSE {val_loss:.4f}")

    if pat_cnt >= patience:
        print(f"Early-stopping at epoch {epoch}")
        break

# 6. Evaluation on test set ────────────────────────────────────────────────────
model.load_state_dict(best_state)
model.eval()
with torch.no_grad():
    pred_scaled = model(data.x, data.edge_index).cpu().numpy()
    pred_y      = y_scaler.inverse_transform(pred_scaled.reshape(-1, 1)).flatten()

true_y = y.values.flatten()

test_mask_np = data.test_mask.cpu().numpy()
mse  = np.mean((pred_y[test_mask_np] - true_y[test_idx])**2)
mae  = np.mean(np.abs(pred_y[test_mask_np] - true_y[test_idx]))
ssr  = ((pred_y[test_mask_np] - true_y[test_idx])**2).sum()
sst  = ((true_y[test_idx] - true_y[test_idx].mean())**2).sum()
r2   = 1 - ssr/sst

print(f"\nTest metrics (natural units):\n"
      f" • MSE  : {mse:,.2f}\n"
      f" • MAE  : {mae:,.2f}\n"
      f" • R²   : {r2:.3f}")
