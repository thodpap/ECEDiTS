from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.optim import Adam
from torch.utils.data import DataLoader, Dataset

from cnn_prototype import CNNPrototype
from dataset_transformation import parse_dataset


parser = argparse.ArgumentParser()
parser.add_argument("--csv", required=True, help="CSV with job traces")
parser.add_argument("--epochs", type=int, default=200)
parser.add_argument("--cut", type=float, default=0.8)
parser.add_argument("--validation_split", type=float, default=0.1)
parser.add_argument("--batch_size", type=int, default=512)
parser.add_argument("--learning_rate", type=float, default=1e-4)
parser.add_argument("--weight_decay", type=float, default=0.0)
parser.add_argument("--patience", type=int, default=5)
parser.add_argument("--target_scaling", action="store_true")
parser.add_argument("--loss", choices=["mse", "l1", "huber"], default="l1")
parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")

args = parser.parse_args()
DEVICE = torch.device(args.device)


class VectorDataset(Dataset):
    def __init__(self, x_sparse, y_array):
        self.x_sparse = x_sparse
        self.y = y_array

    def __len__(self):
        return self.x_sparse.shape[0]

    def __getitem__(self, idx):
        x = self.x_sparse[idx].toarray().squeeze().astype(np.float32)
        x = np.expand_dims(x, axis=0)  # [1, num_features] for Conv1d
        y = np.array([self.y[idx]], dtype=np.float32)
        return torch.from_numpy(x), torch.from_numpy(y)


print(f"▶ Loading {args.csv}")
raw_df = pd.read_csv(args.csv)
(
    X_train,
    y_train,
    X_val,
    y_val,
    X_future,
    y_future,
    num_scaler,
    target_scaler,
    feature_cols,
    train_df,
    val_df,
    future_test_df,
    known_categories,
) = parse_dataset(
    raw_df,
    cut=args.cut,
    validation_split=args.validation_split,
    target_scaling=args.target_scaling,
)

future_test_df.to_csv("../datasets/test_split.csv", index=False)
print("✅ Saved test split to ../datasets/test_split.csv")

train_loader = DataLoader(VectorDataset(X_train, y_train), batch_size=args.batch_size, shuffle=False)
val_loader = DataLoader(VectorDataset(X_val, y_val), batch_size=args.batch_size, shuffle=False)

model = CNNPrototype(input_channels=1, num_outputs=1).to(DEVICE)

if args.loss == "mse":
    criterion = nn.MSELoss()
elif args.loss == "l1":
    criterion = nn.L1Loss()
else:
    criterion = nn.HuberLoss(delta=1.0)

optimizer = Adam(model.parameters(), lr=args.learning_rate, weight_decay=args.weight_decay)

print("▶ Training 1D CNN …")
best_val = float("inf")
patience_ctr = 0

for epoch in range(1, args.epochs + 1):
    model.train()
    train_loss_sum, train_n = 0.0, 0

    for x, y in train_loader:
        x, y = x.to(DEVICE), y.to(DEVICE)
        optimizer.zero_grad()
        pred = model(x)
        loss = criterion(pred, y)
        loss.backward()
        optimizer.step()

        train_loss_sum += loss.item() * x.size(0)
        train_n += x.size(0)

    model.eval()
    val_loss_sum, val_n = 0.0, 0
    with torch.no_grad():
        for x, y in val_loader:
            x, y = x.to(DEVICE), y.to(DEVICE)
            pred = model(x)
            loss = criterion(pred, y)
            val_loss_sum += loss.item() * x.size(0)
            val_n += x.size(0)

    train_loss = train_loss_sum / max(train_n, 1)
    val_loss = val_loss_sum / max(val_n, 1)

    scale = target_scaler.scale_[0] if target_scaler is not None else 1.0
    if args.loss == "mse":
        train_metric = math.sqrt(train_loss) * scale
        val_metric = math.sqrt(val_loss) * scale
        metric_name = "RMSE"
    else:
        train_metric = train_loss * scale
        val_metric = val_loss * scale
        metric_name = "MAE"

    print(f"Epoch {epoch:03d} | {metric_name}_train={train_metric:8.3f} | {metric_name}_val={val_metric:8.3f}")

    if val_metric < best_val:
        best_val = val_metric
        patience_ctr = 0
        torch.save(model.state_dict(), "best_cnn.pt")
    else:
        patience_ctr += 1
        if patience_ctr > args.patience:
            print("⏹️ Early stopping triggered")
            break


print("▶ Saving bundle …")
bundle = {
    "model_state_dict": torch.load("best_cnn.pt", map_location="cpu"),
    "feature_cols": feature_cols,
    "numeric_scales": num_scaler.scale_.tolist(),
    "known_categories": known_categories,
    "target_mean": float(target_scaler.mean_[0]) if target_scaler is not None else 0.0,
    "target_scale": float(target_scaler.scale_[0]) if target_scaler is not None else 1.0,
    "target_scaling": args.target_scaling,
    "model_type": "cnn1d",
}
torch.save(bundle, "cnn_power_predictor.pth")
print("✅ Saved bundle -> cnn_power_predictor.pth")


print("▶ Evaluating on future split …")
model.load_state_dict(torch.load("best_cnn.pt", map_location=DEVICE))
model.eval()

future_loader = DataLoader(VectorDataset(X_future, y_future), batch_size=args.batch_size, shuffle=False)

preds = []
with torch.no_grad():
    for x, _ in future_loader:
        x = x.to(DEVICE)
        p = model(x).cpu().numpy().reshape(-1)
        preds.append(p)

pred_norm = np.concatenate(preds) if preds else np.array([], dtype=np.float32)
y_pred = pred_norm * bundle["target_scale"] + bundle["target_mean"]
y_true = y_future * bundle["target_scale"] + bundle["target_mean"]

err = y_pred - y_true
abs_err = np.abs(err)
pct_error = np.where(y_true != 0, (abs_err / y_true) * 100.0, np.nan)

results_df = pd.DataFrame(
    {
        "y_true": y_true,
        "y_pred": y_pred,
        "error": err,
        "abs_error": abs_err,
        "pct_error": pct_error,
    }
)

out_name = f"future_predictions_with_errors_{Path(args.csv).stem}.csv"
results_df.to_csv(out_name, index=False)

mae = float(np.mean(abs_err)) if len(abs_err) else float("nan")
rmse = float(np.sqrt(np.mean(err ** 2))) if len(err) else float("nan")
print(f"✅ Future MAE: {mae:.3f} W")
print(f"✅ Future RMSE: {rmse:.3f} W")
print(f"✅ Saved predictions -> {out_name}")
