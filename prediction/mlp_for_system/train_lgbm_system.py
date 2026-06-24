import os
import re
import joblib
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from lightgbm import LGBMRegressor
from pathlib import Path

def _reduce_power(x):
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(vals.mean())
    return np.nan if pd.isna(x) else float(x)

def train():
    csv_path = Path("prediction/datasets/job_table.csv")
    print(f"Loading {csv_path}...")
    df = pd.read_csv(csv_path)
    
    df["node_power_consumption"] = df["node_power_consumption"].apply(_reduce_power)
    df.dropna(subset=["num_cores_req", "num_gpus_req", "mem_req", "node_power_consumption", "start_time"], inplace=True)
    
    df["start_time"] = pd.to_datetime(df["start_time"])
    df.sort_values("start_time", inplace=True)
    df.reset_index(drop=True, inplace=True)
    
    n_total = len(df)
    cut_idx = int(0.8 * n_total)
    train_val_df = df.iloc[:cut_idx].copy()
    
    train_size = int(len(train_val_df) * 0.9)
    train_df = train_val_df.iloc[:train_size].copy()
    
    feature_cols = ["num_cores_req", "num_gpus_req", "mem_req"]
    X_train_raw = train_df[feature_cols].values
    y_train_raw = train_df["node_power_consumption"].values
    
    num_scaler = StandardScaler(with_mean=False)
    X_train = num_scaler.fit_transform(X_train_raw)
    
    target_scaler = StandardScaler()
    y_train = target_scaler.fit_transform(y_train_raw.reshape(-1, 1)).ravel()
    
    print("Training LightGBM on 3 inputs with target scaling...")
    model = LGBMRegressor(
        n_estimators=300,
        learning_rate=0.02,
        num_leaves=255,
        max_depth=12,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=43,
        n_jobs=-1
    )
    model.fit(X_train, y_train)
    
    out_path = Path("prediction/mlp_for_system/lgbm_system_model.joblib")
    joblib.dump({
        "model": model,
        "num_scaler": num_scaler,
        "target_scaler": target_scaler,
        "feature_cols": feature_cols
    }, out_path)
    print(f"Saved model to {out_path}")

if __name__ == "__main__":
    train()
