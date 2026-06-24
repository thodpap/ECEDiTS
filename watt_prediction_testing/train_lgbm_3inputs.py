import os
import joblib
import pandas as pd
import numpy as np
from pathlib import Path
from lightgbm import LGBMRegressor
from sklearn.preprocessing import StandardScaler

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
CSV_PATH = PROJECT_ROOT / "prediction" / "datasets" / "job_table.csv"

def _reduce_power(x):
    import re
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(vals.mean())
    return np.nan if pd.isna(x) else float(x)

def train_lgbm():
    print(f"Loading {CSV_PATH}...")
    df = pd.read_csv(CSV_PATH)
    
    df["node_power_consumption"] = df["node_power_consumption"].apply(_reduce_power)
    df.dropna(subset=["num_cores_req", "num_gpus_req", "mem_req", "node_power_consumption", "start_time"], inplace=True)
    
    df["start_time"] = pd.to_datetime(df["start_time"])
    df.sort_values("start_time", inplace=True)
    df.reset_index(drop=True, inplace=True)
    
    n_total = len(df)
    cut_idx = int(0.8 * n_total)
    train_val_df = df.iloc[:cut_idx].copy()
    
    feature_cols = ["num_cores_req", "num_gpus_req", "mem_req"]
    X_train_raw = train_val_df[feature_cols].values
    y_train = train_val_df["node_power_consumption"].values
    
    num_scaler = StandardScaler(with_mean=False)
    X_train = num_scaler.fit_transform(X_train_raw)
    
    # Best model params: n=600, leaves=511, max_depth=15, learning_rate=0.02
    model = LGBMRegressor(
        n_estimators=600,
        learning_rate=0.02,
        num_leaves=511,
        max_depth=15,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=43,
        n_jobs=-1
    )
    print("Training LightGBM on 3 inputs...")
    model.fit(X_train, y_train)
    
    out_path = BASE_DIR / "lgbm_3inputs_model.joblib"
    joblib.dump({"model": model, "scaler": num_scaler}, out_path)
    print(f"Saved model to {out_path}")

if __name__ == "__main__":
    train_lgbm()
