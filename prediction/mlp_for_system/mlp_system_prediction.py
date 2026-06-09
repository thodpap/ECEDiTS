#!/usr/bin/env python3
import os
import sys
import math
import argparse
import re
import json
from pathlib import Path
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset
from torch.optim import Adam
from sklearn.preprocessing import StandardScaler

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent.parent

# --- Helper functions for data loading & parsing ---

def _reduce_power(x):
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(vals.mean())
    return np.nan if pd.isna(x) else float(x)

def calculate_metrics(y_true, y_pred):
    err = y_pred - y_true
    abs_err = np.abs(err)
    
    mae = float(np.mean(abs_err))
    med_ae = float(np.median(abs_err))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    
    mean_true = float(np.mean(y_true))
    nrmse = float(rmse / mean_true) if mean_true > 0 else float('nan')
    mbe = float(np.mean(err))
    
    ss_res = float(np.sum(err ** 2))
    ss_tot = float(np.sum((y_true - mean_true) ** 2))
    r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else float('nan')
    
    denom = np.where(y_true == 0, np.nan, y_true)
    mape = float(np.nanmean(abs_err / denom) * 100.0)
    
    sum_true = float(np.sum(y_true))
    wmape = float(np.sum(abs_err) / sum_true * 100.0) if sum_true > 0 else float('nan')
    
    max_err = float(np.max(abs_err))
    
    return {
        "MAE": mae,
        "MedAE": med_ae,
        "RMSE": rmse,
        "NRMSE": nrmse,
        "MBE": mbe,
        "R2": r2,
        "MAPE_%": mape,
        "WMAPE_%": wmape,
        "Max_Error": max_err
    }

class SystemPowerMLP(nn.Module):
    def __init__(self, in_feats: int = 3, hidden: int = 128, dropout: float = 0.2):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_feats, hidden),
            nn.ReLU(),
            nn.Dropout(dropout) if dropout > 0 else nn.Identity(),
            nn.Linear(hidden, hidden),
            nn.ReLU(),
            nn.Dropout(dropout) if dropout > 0 else nn.Identity(),
            nn.Linear(hidden, 1)
        )
    def forward(self, x):
        return self.net(x)

class JobDataset(Dataset):
    def __init__(self, X, y):
        self.X = torch.tensor(X, dtype=torch.float32)
        self.y = torch.tensor(y, dtype=torch.float32).unsqueeze(1)
    def __len__(self):
        return len(self.X)
    def __getitem__(self, idx):
        return self.X[idx], self.y[idx]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv", default=str(SCRIPT_DIR.parent / "datasets" / "job_table.csv"))
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--hidden", type=int, default=128)
    parser.add_argument("--batch_size", type=int, default=2048)
    parser.add_argument("--learning_rate", type=float, default=1e-3)
    parser.add_argument("--patience", type=int, default=5)
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--target_scaling", action="store_true")
    
    args = parser.parse_args()
    DEVICE = torch.device(args.device)
    
    # 1. Load data
    csv_path = Path(args.csv)
    print(f"▶ Loading {csv_path}...")
    df = pd.read_csv(csv_path)
    
    # Clean target
    df["node_power_consumption"] = df["node_power_consumption"].apply(_reduce_power)
    df.dropna(subset=["num_cores_req", "num_gpus_req", "mem_req", "node_power_consumption", "start_time"], inplace=True)
    
    # Chronological sort
    df["start_time"] = pd.to_datetime(df["start_time"])
    df.sort_values("start_time", inplace=True)
    df.reset_index(drop=True, inplace=True)
    
    # Split
    n_total = len(df)
    cut_idx = int(0.8 * n_total)
    train_val_df = df.iloc[:cut_idx].copy()
    future_test_df = df.iloc[cut_idx:].copy()
    
    train_size = int(len(train_val_df) * 0.9)
    train_df = train_val_df.iloc[:train_size].copy()
    val_df = train_val_df.iloc[train_size:].copy()
    
    # Extract only the 3 requested features
    feature_cols = ["num_cores_req", "num_gpus_req", "mem_req"]
    X_train_raw = train_df[feature_cols].values
    X_val_raw = val_df[feature_cols].values
    X_future_raw = future_test_df[feature_cols].values
    
    y_train_raw = train_df["node_power_consumption"].values
    y_val_raw = val_df["node_power_consumption"].values
    y_future_raw = future_test_df["node_power_consumption"].values
    
    # Scale features
    num_scaler = StandardScaler(with_mean=False)
    X_train = num_scaler.fit_transform(X_train_raw)
    X_val = num_scaler.transform(X_val_raw)
    X_future = num_scaler.transform(X_future_raw)
    
    # Scale target if requested
    if args.target_scaling:
        target_scaler = StandardScaler()
        y_train = target_scaler.fit_transform(y_train_raw.reshape(-1, 1)).ravel()
        y_val = target_scaler.transform(y_val_raw.reshape(-1, 1)).ravel()
        y_future = target_scaler.transform(y_future_raw.reshape(-1, 1)).ravel()
    else:
        target_scaler = None
        y_train = y_train_raw
        y_val = y_val_raw
        y_future = y_future_raw
        
    print(f"Split sizes: train={len(X_train)} val={len(X_val)} future={len(X_future)}")
    print(f"Features used: {feature_cols}")
    
    train_loader = DataLoader(JobDataset(X_train, y_train), batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(JobDataset(X_val, y_val), batch_size=args.batch_size, shuffle=False)
    
    model = SystemPowerMLP(in_feats=3, hidden=args.hidden).to(DEVICE)
    criterion = nn.L1Loss() # MAE loss
    optimizer = Adam(model.parameters(), lr=args.learning_rate)
    
    best_val_loss = float("inf")
    patience_counter = 0
    best_model_path = SCRIPT_DIR / "system_mlp_model.pt"
    
    print("▶ Training model...")
    for epoch in range(args.epochs):
        model.train()
        train_loss = 0.0
        for x_batch, y_batch in train_loader:
            x_batch, y_batch = x_batch.to(DEVICE), y_batch.to(DEVICE)
            optimizer.zero_grad()
            pred = model(x_batch)
            loss = criterion(pred, y_batch)
            loss.backward()
            optimizer.step()
            train_loss += loss.item() * len(x_batch)
            
        train_loss /= len(train_loader.dataset)
        
        # Validation
        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for x_batch, y_batch in val_loader:
                x_batch, y_batch = x_batch.to(DEVICE), y_batch.to(DEVICE)
                pred = model(x_batch)
                loss = criterion(pred, y_batch)
                val_loss += loss.item() * len(x_batch)
        val_loss /= len(val_loader.dataset)
        
        # Invert scale for printing if target scaling was used
        print_train_loss = train_loss
        print_val_loss = val_loss
        if target_scaler is not None:
            print_train_loss *= target_scaler.scale_[0]
            print_val_loss *= target_scaler.scale_[0]
            
        print(f"Epoch {epoch+1:03d} | MAE_train={print_train_loss:.3f} W | MAE_val={print_val_loss:.3f} W")
        
        # Check early stopping
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            patience_counter = 0
            torch.save(model.state_dict(), best_model_path)
        else:
            patience_counter += 1
            if patience_counter >= args.patience:
                print("⏹️ Early stopping triggered.")
                break
                
    # 4. Evaluation on Future Test Split
    print("▶ Evaluating on future test split...")
    model.load_state_dict(torch.load(best_model_path, map_location=DEVICE))
    model.eval()
    
    future_loader = DataLoader(JobDataset(X_future, y_future), batch_size=args.batch_size, shuffle=False)
    preds = []
    with torch.no_grad():
        for x_batch, _ in future_loader:
            x_batch = x_batch.to(DEVICE)
            pred = model(x_batch).cpu().numpy().reshape(-1)
            preds.append(pred)
            
    y_pred_scaled = np.concatenate(preds)
    
    if target_scaler is not None:
        y_pred = target_scaler.inverse_transform(y_pred_scaled.reshape(-1, 1)).ravel()
    else:
        y_pred = y_pred_scaled
        
    y_true = y_future_raw
    
    # Save predictions with errors
    err = y_pred - y_true
    abs_err = np.abs(err)
    pct_error = np.where(y_true != 0, (abs_err / y_true) * 100.0, np.nan)
    
    results_df = pd.DataFrame({
        "y_true": y_true,
        "y_pred": y_pred,
        "error": err,
        "abs_error": abs_err,
        "pct_error": pct_error
    })
    
    csv_out_path = SCRIPT_DIR / "future_predictions_with_errors_system.csv"
    results_df.to_csv(csv_out_path, index=False)
    print(f"✅ Saved predictions -> {csv_out_path}")
    
    metrics = calculate_metrics(y_true, y_pred)
    print("\n=== System MLP Evaluation Metrics (Future Test Set) ===")
    for k, v in metrics.items():
        print(f"  {k:>12}: {v:,.3f}")
        
    json_out_path = SCRIPT_DIR / "summary_system.json"
    with open(json_out_path, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"💾 Saved metrics summary -> {json_out_path}")

if __name__ == "__main__":
    main()
