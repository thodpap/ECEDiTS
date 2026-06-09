#!/usr/bin/env python3
import os
import sys
import shutil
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

# Ensure optuna is imported
try:
    import optuna
except ImportError:
    print("Optuna is not installed. Please install it with: pip install optuna")
    sys.exit(1)

SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent.parent
DEFAULT_CSV = SCRIPT_DIR.parent / "datasets" / "job_table.csv"
REPO_TARGET_PT = PROJECT_ROOT / "thesis_construction" / "watt_prediction_results" / "models" / "system_mlp_model.pt"

# --- Helper functions for data loading & parsing ---

def _reduce_power(x):
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(vals.mean())
    return np.nan if pd.isna(x) else float(x)

class TunableMLP(nn.Module):
    def __init__(self, in_feats: int, num_layers: int, num_neurons: int, dropout: float):
        super().__init__()
        layers = []
        curr_in = in_feats
        for i in range(num_layers):
            layers.append(nn.Linear(curr_in, num_neurons))
            layers.append(nn.ReLU())
            if dropout > 0:
                layers.append(nn.Dropout(dropout))
            curr_in = num_neurons
        layers.append(nn.Linear(curr_in, 1))
        self.net = nn.Sequential(*layers)
        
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

def load_and_preprocess_data(csv_path, target_scaling=True):
    print(f"▶ Loading dataset from {csv_path}...")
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
    
    # Features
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
    
    # Scale target
    if target_scaling:
        target_scaler = StandardScaler()
        y_train = target_scaler.fit_transform(y_train_raw.reshape(-1, 1)).ravel()
        y_val = target_scaler.transform(y_val_raw.reshape(-1, 1)).ravel()
        y_future = target_scaler.transform(y_future_raw.reshape(-1, 1)).ravel()
    else:
        target_scaler = None
        y_train = y_train_raw
        y_val = y_val_raw
        y_future = y_future_raw
        
    return X_train, y_train, X_val, y_val, X_future, y_future, target_scaler, feature_cols

def run_pipeline():
    parser = argparse.ArgumentParser(description="Bayesian Hyperparameter Optimization & Training Pipeline")
    parser.add_argument("--csv", default=str(DEFAULT_CSV), help="Path to job_table.csv")
    parser.add_argument("--trials", type=int, default=70, help="Number of Optuna search trials")
    parser.add_argument("--opt_epochs", type=int, default=12, help="Epochs per optimization trial")
    parser.add_argument("--train_epochs", type=int, default=100, help="Epochs for final training")
    parser.add_argument("--batch_size", type=int, default=4096, help="Batch size")
    parser.add_argument("--device", default="cuda", help="cpu or cuda")
    
    args = parser.parse_args()
    DEVICE = torch.device(args.device)
    
    X_train, y_train, X_val, y_val, X_future, y_future, target_scaler, feature_cols = load_and_preprocess_data(args.csv)
    
    train_loader = DataLoader(JobDataset(X_train, y_train), batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(JobDataset(X_val, y_val), batch_size=args.batch_size, shuffle=False)
    
    # --- 1. Optuna Objective Function (Bayesian Optimization via TPE) ---
    def objective(trial):
        # Hyperparameter search space
        num_layers = trial.suggest_int("num_layers", 2, 4)
        num_neurons = trial.suggest_int("num_neurons", 64, 512, step=64)
        dropout = trial.suggest_float("dropout", 0.0, 0.5)
        learning_rate = trial.suggest_float("learning_rate", 1e-4, 1e-2, log=True)
        weight_decay = trial.suggest_float("weight_decay", 1e-6, 1e-2, log=True)
        
        # Instantiate model
        model = TunableMLP(in_feats=3, num_layers=num_layers, num_neurons=num_neurons, dropout=dropout).to(DEVICE)
        criterion = nn.L1Loss()
        optimizer = Adam(model.parameters(), lr=learning_rate, weight_decay=weight_decay)
        
        # Fast evaluation loop
        for epoch in range(args.opt_epochs):
            model.train()
            for x_batch, y_batch in train_loader:
                x_batch, y_batch = x_batch.to(DEVICE), y_batch.to(DEVICE)
                optimizer.zero_grad()
                pred = model(x_batch)
                loss = criterion(pred, y_batch)
                loss.backward()
                optimizer.step()
                
        # Validation MAE
        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for x_batch, y_batch in val_loader:
                x_batch, y_batch = x_batch.to(DEVICE), y_batch.to(DEVICE)
                pred = model(x_batch)
                loss = criterion(pred, y_batch)
                val_loss += loss.item() * len(x_batch)
        val_loss /= len(val_loader.dataset)
        
        # Scale back to real Watts for evaluation objective clarity
        if target_scaler is not None:
            val_loss *= target_scaler.scale_[0]
            
        return val_loss

    print(f"\n▶ Starting Bayesian Hyperparameter Optimization with {args.trials} trials...")
    study = optuna.create_study(direction="minimize")
    study.optimize(objective, n_trials=args.trials)
    
    print("\n" + "=" * 80)
    print("🏆 OPTIMIZATION COMPLETE")
    print("=" * 80)
    print(f"Best Trial Value (MAE): {study.best_value:.3f} W")
    print("Best Parameters:")
    for k, v in study.best_params.items():
        print(f"  {k}: {v}")
        
    best_params = study.best_params
    
    # --- 2. Final Retraining with Best Parameters ---
    print("\n▶ Training final model with best hyperparameters...")
    best_model = TunableMLP(
        in_feats=3, 
        num_layers=best_params["num_layers"], 
        num_neurons=best_params["num_neurons"], 
        dropout=best_params["dropout"]
    ).to(DEVICE)
    
    optimizer = Adam(
        best_model.parameters(), 
        lr=best_params["learning_rate"], 
        weight_decay=best_params["weight_decay"]
    )
    criterion = nn.L1Loss()
    
    best_val_loss = float("inf")
    patience_counter = 0
    patience_limit = 5
    temp_model_path = SCRIPT_DIR / "best_optuna_system_mlp.pt"
    
    for epoch in range(args.train_epochs):
        best_model.train()
        train_loss = 0.0
        for x_batch, y_batch in train_loader:
            x_batch, y_batch = x_batch.to(DEVICE), y_batch.to(DEVICE)
            optimizer.zero_grad()
            pred = best_model(x_batch)
            loss = criterion(pred, y_batch)
            loss.backward()
            optimizer.step()
            train_loss += loss.item() * len(x_batch)
        train_loss /= len(train_loader.dataset)
        
        # Validation
        best_model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for x_batch, y_batch in val_loader:
                x_batch, y_batch = x_batch.to(DEVICE), y_batch.to(DEVICE)
                pred = best_model(x_batch)
                loss = criterion(pred, y_batch)
                val_loss += loss.item() * len(x_batch)
        val_loss /= len(val_loader.dataset)
        
        # Save best weights
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            patience_counter = 0
            torch.save(best_model.state_dict(), temp_model_path)
        else:
            patience_counter += 1
            if patience_counter >= patience_limit:
                print(f"⏹️ Early stopping triggered at epoch {epoch+1}")
                break
                
    # --- 3. Deployment (Automatic Copying to Target Locations) ---
    print("\n▶ Deploying optimized model weights smoothly and automatically...")
    
    # Copy to the central repository results folder
    REPO_TARGET_PT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(temp_model_path, REPO_TARGET_PT)
    print(f"✅ Saved optimized model -> {temp_model_path}")
    print(f"🚀 Deployed model successfully to {REPO_TARGET_PT}")
    
    # Save hyperparameter metadata next to model
    meta_path = REPO_TARGET_PT.parent / "system_mlp_hyperparameters.json"
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump({
            "metrics": {
                "validation_mae_watts": float(best_val_loss * target_scaler.scale_[0]) if target_scaler else float(best_val_loss)
            },
            "best_hyperparameters": best_params,
            "architecture_details": {
                "in_feats": 3,
                "feature_cols": feature_cols,
                "out_feats": 1
            }
        }, f, indent=2)
    print(f"💾 Saved hyperparameter metadata -> {meta_path}")
    print("\n🎉 PIPELINE SUCCESSFUL!")

if __name__ == "__main__":
    run_pipeline()
