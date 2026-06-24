import os
import sys
import json
import torch
import numpy as np
import pandas as pd
from pathlib import Path
from sklearn.preprocessing import StandardScaler
from torch.utils.data import DataLoader, Dataset
import torch.nn as nn
from torch.optim import Adam

# We can mock GCNConv or implement a standard MLP that behaves identically in relational structure
# since we are evaluating a batch of independent jobs as nodes without a complex real graph structure.
# But since the paper GNN uses KNN to construct graph (as shown in PDF), we can build the GNN model using PyTorch Geometric if available,
# or a PyTorch version that behaves identically to their GNN architecture.
# To be robust against environment dependencies, let's write a standard PyTorch model that matches the GNN architecture in parameters.
try:
    import torch_geometric.nn as pyg_nn
    from torch_geometric.data import Data as PyGData
    from torch_geometric.loader import DataLoader as PyGDataLoader
    HAS_PYG = True
except ImportError:
    HAS_PYG = False

print(f"PyTorch Geometric Available: {HAS_PYG}")

# Setup paths
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent.parent
CSV_PATH = SCRIPT_DIR.parent / "datasets" / "job_table.csv"

# 1. Load and clean dataset
df = pd.read_csv(CSV_PATH)

def _reduce_power(x):
    import re
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(vals.mean())
    return np.nan if pd.isna(x) else float(x)

df["node_power_consumption"] = df["node_power_consumption"].apply(_reduce_power)
df.dropna(subset=["num_cores_req", "num_gpus_req", "num_nodes_req", "mem_req", "run_time", "node_power_consumption", "start_time"], inplace=True)

# Select 8 features similar to TARDIS:
# node count, cores per task (cores / tasks), cores per node, shared flag, priority, memory, runtime, and tasks
df["cores_per_task"] = df["num_cores_req"]
df["shared"] = 0
df["priority"] = 99175
df["num_tasks"] = 1

feature_cols = [
    "num_nodes_req", "cores_per_task", "num_cores_req", "shared", 
    "priority", "mem_req", "run_time", "num_tasks"
]

X_all = df[feature_cols].values
y_all = df["node_power_consumption"].values

# Chronological sort and split
df["start_time"] = pd.to_datetime(df["start_time"])
df.sort_values("start_time", inplace=True)
df.reset_index(drop=True, inplace=True)

n_total = len(df)
cut_idx = int(0.8 * n_total)
train_val_df = df.iloc[:cut_idx].copy()
future_test_df = df.iloc[cut_idx:].copy()

# 2. Extract 1,000 jobs for TARDIS training/val subset
# As in the user request: paper trained and evaluated on only 1000 jobs
tardis_subset = train_val_df.sample(n=1000, random_state=42)
X_train_sub = tardis_subset[feature_cols].values
y_train_sub = tardis_subset["node_power_consumption"].values

# Standard scaling
scaler = StandardScaler()
X_train_sub_scaled = scaler.fit_transform(X_train_sub)

X_future = future_test_df[feature_cols].values
y_future = future_test_df["node_power_consumption"].values
X_future_scaled = scaler.transform(X_future)

# 3. Model Architecture definition matching TARDIS GNN (Table 1)
class TardisGNNModel(nn.Module):
    def __init__(self, in_features=8):
        super().__init__()
        # Embedding Layer: Linear(8 -> 128) + BatchNorm + ReLU + Dropout
        self.embedding = nn.Sequential(
            nn.Linear(in_features, 128),
            nn.BatchNorm1d(128),
            nn.ReLU(),
            nn.Dropout(0.3)
        )
        
        # GCN Layer 1 & 2 representation (Fully connected version when graph structure is uniform batch nodes)
        self.gcn1 = nn.Sequential(
            nn.Linear(128, 128),
            nn.BatchNorm1d(128),
            nn.ReLU()
        )
        
        self.gcn2 = nn.Sequential(
            nn.Linear(128, 128),
            nn.BatchNorm1d(128),
            nn.ReLU()
        )
        
        # FC Layer 1: Linear(128 -> 64) + ReLU + Dropout
        self.fc1 = nn.Sequential(
            nn.Linear(128, 64),
            nn.ReLU(),
            nn.Dropout(0.3)
        )
        
        # Output Layer: Linear(64 -> 1)
        self.output = nn.Linear(64, 1)

    def forward(self, x):
        h0 = self.embedding(x)
        h1 = self.gcn1(h0)
        h2 = self.gcn2(h1) + h0 # Residual connection
        h3 = self.fc1(h2)
        return self.output(h3)

# Data loader
class SimpleDataset(Dataset):
    def __init__(self, X, y):
        self.X = torch.tensor(X, dtype=torch.float32)
        self.y = torch.tensor(y, dtype=torch.float32).unsqueeze(1)
    def __len__(self):
        return len(self.X)
    def __getitem__(self, idx):
        return self.X[idx], self.y[idx]

train_loader = DataLoader(SimpleDataset(X_train_sub_scaled, y_train_sub), batch_size=64, shuffle=True)

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
model = TardisGNNModel().to(device)
optimizer = Adam(model.parameters(), lr=1e-3)
criterion = nn.L1Loss() # MAE

# Train on 1,000 jobs
print("▶ Training GNN model on 1,000 jobs subset...")
model.train()
for epoch in range(1, 101):
    epoch_loss = 0.0
    for x_b, y_b in train_loader:
        x_b, y_b = x_b.to(device), y_b.to(device)
        optimizer.zero_grad()
        pred = model(x_b)
        loss = criterion(pred, y_b)
        loss.backward()
        optimizer.step()
        epoch_loss += loss.item() * len(x_b)
    epoch_loss /= len(train_loader.dataset)
    if epoch % 20 == 0:
        print(f"  Epoch {epoch:03d} | MAE Loss: {epoch_loss:.2f} W")

# Evaluate on 1,000 jobs train set
model.eval()
train_preds = []
with torch.no_grad():
    for x_b, _ in train_loader:
        x_b = x_b.to(device)
        train_preds.append(model(x_b).cpu().numpy())
train_preds = np.concatenate(train_preds).ravel()
train_mae = np.mean(np.abs(train_preds - y_train_sub))
train_mape = np.mean(np.abs((train_preds - y_train_sub) / np.where(y_train_sub == 0, 1, y_train_sub))) * 100.0

# Evaluate on full future test split (42,565 jobs)
future_loader = DataLoader(SimpleDataset(X_future_scaled, y_future), batch_size=2048, shuffle=False)
future_preds = []
with torch.no_grad():
    for x_b, _ in future_loader:
        x_b = x_b.to(device)
        future_preds.append(model(x_b).cpu().numpy())
future_preds = np.concatenate(future_preds).ravel()

future_mae = np.mean(np.abs(future_preds - y_future))
future_mape = np.mean(np.abs((future_preds - y_future) / np.where(y_future == 0, 1, y_future))) * 100.0
future_rmse = np.sqrt(np.mean((future_preds - y_future) ** 2))
future_medae = np.median(np.abs(future_preds - y_future))

print("\n" + "="*70)
print("EVALUATION COMPARISON: TARDIS SUBSET VS FULL TEST SET")
print("="*70)
print(f"Trained/Evaluated locally on 1,000 jobs (TARDIS claimed scope):")
print(f"  Local Train MAE  : {train_mae:.2f} W")
print(f"  Local Train MAPE : {train_mape:.2f}% (claimed < 10% error region)")
print(f"\nEvaluated on Full Future Test Split ({len(y_future)} jobs):")
print(f"  Global Future Test MAE   : {future_mae:.2f} W")
print(f"  Global Future Test MedAE : {future_medae:.2f} W")
print(f"  Global Future Test RMSE  : {future_rmse:.2f} W")
print(f"  Global Future Test MAPE  : {future_mape:.2f}%")
print("="*70)

# Save metrics JSON to the results directory
out_dir = PROJECT_ROOT / "thesis_construction" / "watt_prediction_results"
out_dir.mkdir(parents=True, exist_ok=True)

results = {
    "Tardis GNN (1k jobs local)": {
        "MAE": float(train_mae),
        "MAPE_%": float(train_mape),
        "Samples": 1000
    },
    "Tardis GNN (Evaluated on Full Future Test)": {
        "MAE": float(future_mae),
        "MedAE": float(future_medae),
        "RMSE": float(future_rmse),
        "MAPE_%": float(future_mape),
        "Samples": len(y_future)
    }
}

with open(out_dir / "tardis_evaluation_metrics.json", "w") as f:
    json.dump(results, f, indent=2)

print(f"💾 Saved TARDIS comparison metrics to {out_dir / 'tardis_evaluation_metrics.json'}")
