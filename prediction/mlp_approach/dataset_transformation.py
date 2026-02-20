from typing import List, Tuple, Union
import numpy as np
import pandas as pd
import re
from scipy import sparse
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split

from constants import *  # NUMERIC_COLS, TARGET_RAW, TARGET_COL


def _reduce_power(x: Union[str, float, int]):
    """Helper: convert "[1, 2, …]" strings → mean(float) or keep numeric."""
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(vals.mean())
    return np.nan if pd.isna(x) else float(x)


def parse_dataset(
    df: pd.DataFrame,
    args,
) -> Tuple[
    sparse.csr_matrix, np.ndarray,  # X_train, y_train
    sparse.csr_matrix, np.ndarray,  # X_val,   y_val
    sparse.csr_matrix, np.ndarray,  # X_future, y_future
    StandardScaler, StandardScaler, None,  # num_scaler, y_scaler, (no ohe)
    List[str], List[str],  # feature_names (empty list), full_feature_names
]:
    """Clean, split and *sparsely* encode the dataset.

    - **No per‑row dense feature arrays** are stored in the DataFrames → far lower RAM.
    - Returns sparse CSR matrices (X_*) and scaled targets (y_*).
    - Splits data chronologically (oldest to newest) for temporal prediction:
      * First `cut` oldest jobs → train + validation
      * Remaining newest jobs → future test
      * Within train+val: oldest (1-validation_split) → train, newest validation_split → validation
    - Still returns the individual transformers so you can save/ reload them.
    """

    # 1. Validate & clean raw power column --------------------------------
    
    required_cols = set(NUMERIC_COLS + [TARGET_RAW, "start_time"])
    missing = required_cols.difference(df.columns)
    
    if missing:
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}")

    print("∅ Reducing raw power column: if job uses multiple nodes, taking mean of power consumption…")
    df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)
    df.dropna(subset=NUMERIC_COLS + [TARGET_RAW, "start_time"], inplace=True)

    # 2. Compute target column -----------------------------------------
    print(df[TARGET_RAW])
    df[TARGET_COL] = df[TARGET_RAW] #/ df["num_nodes_alloc"].clip(lower=1) 
    print("Target watts stats:\n", df[TARGET_COL].describe()[["min", "mean", "max"]])

    # 2b. Compute weighted job time (job duration × number of assigned cores/nodes) ---
    
    print("∅ Computing weighted job time (run_time * num_cores_req)…")
    #df['run_time'] = df['run_time'] * (df['num_nodes_req'].clip(lower=1))
    print("Weighted job time stats:\n", df['run_time'].describe()[["min", "mean", "max"]])
    print("these are the priorities: \n",df["priority"])
    # 3. Sort chronologically by start_time (oldest to newest) ----------
    
    print("∅ Sorting chronologically by start_time (oldest to newest)…")
    df["start_time"] = pd.to_datetime(df["start_time"])
    df.sort_values("start_time", inplace=True)
    df.reset_index(drop=True, inplace=True)
    print(f"   Earliest: {df['start_time'].min()}")
    print(f"   Latest:   {df['start_time'].max()}")

    # 4. Chronological split: oldest `cut` for train+val, rest for future -------
    
    n_total = len(df)
    cut_idx = int(args.cut * n_total)
    
    print(f"∅ Chronological split: oldest {args.cut*100:.1f}% ({cut_idx}) for train+val, newest {(1-args.cut)*100:.1f}% ({n_total-cut_idx}) for future test…")
    
    # Oldest `cut` fraction → train+val
    train_val_df = df.iloc[:cut_idx].copy()
    # Newest (1-cut) fraction → future test
    future_test_df = df.iloc[cut_idx:].copy()
    
    print(f"   Train+val set: {len(train_val_df)} jobs (oldest: {train_val_df['start_time'].min()} to {train_val_df['start_time'].max()})")
    print(f"   Future test set: {len(future_test_df)} jobs (oldest: {future_test_df['start_time'].min()} to {future_test_df['start_time'].max()})")

    # 5. Within train+val, chronological split: oldest (1-validation_split) for train, newest for val -------
    
    print(f"∅ Within train+val, chronological split: oldest {(1-args.validation_split)*100:.1f}% for train, newest {args.validation_split*100:.1f}% for validation…")
    
    train_val_size = len(train_val_df)
    train_size = int(train_val_size * (1 - args.validation_split))
    
    train_df = train_val_df.iloc[:train_size].copy()
    val_df = train_val_df.iloc[train_size:].copy()
    
    print(f"   Train set: {len(train_df)} jobs (oldest: {train_df['start_time'].min()} to {train_df['start_time'].max()})")
    print(f"   Val set: {len(val_df)} jobs (oldest: {val_df['start_time'].min()} to {val_df['start_time'].max()})")

    print(f"Summary: total={n_total}  train={len(train_df)}  val={len(val_df)}  future={len(future_test_df)}")

    # 6. Fit feature transformers (sparse‑friendly) ----------------------
    
    print("∅ Fitting feature transformers …")
    num_scaler = StandardScaler(with_mean=False)  # keep sparse compatibility

    # Fit numeric scaler
    num_scaler.fit(train_df[NUMERIC_COLS])

    feature_cols: List[str] = NUMERIC_COLS

     # 7. Optionally fit target scaler -----------------------------------
    #    When target_scaling is enabled, targets are z-score normalised.
    #    When disabled (default), targets remain in raw watts – this is
    #    required for MineLoss thresholds to work correctly.

    use_target_scaling = getattr(args, "target_scaling", False)

    if use_target_scaling:
        print("∅ Fitting target scaler (StandardScaler) …")
        y_scaler = StandardScaler()
        y_scaler.fit(train_df[[TARGET_COL]])
    else:
        print("∅ Target scaling DISABLED – targets are raw watts.")
        y_scaler = None

    # 8. Helper to build sparse feature matrices -------------------------
    
    def _build_features(block: pd.DataFrame) -> sparse.csr_matrix:
        num = num_scaler.transform(block[NUMERIC_COLS]).astype(np.float32)
        return sparse.csr_matrix(num)

    # 9. Transform splits -------------------------------------------------
    
    X_train = _build_features(train_df)
    X_val   = _build_features(val_df)
    X_future = _build_features(future_test_df)

    if y_scaler is not None:
        y_train = y_scaler.transform(train_df[[TARGET_COL]]).astype(np.float32).ravel()
        y_val   = y_scaler.transform(val_df[[TARGET_COL]]).astype(np.float32).ravel()
        y_future = y_scaler.transform(future_test_df[[TARGET_COL]]).astype(np.float32).ravel()
    else:
        y_train = train_df[TARGET_COL].to_numpy(dtype=np.float32)
        y_val   = val_df[TARGET_COL].to_numpy(dtype=np.float32)
        y_future = future_test_df[TARGET_COL].to_numpy(dtype=np.float32)

    return (
        X_train, y_train,
        X_val, y_val,
        X_future, y_future,
        num_scaler, y_scaler, None,
        [], feature_cols,
        train_df, val_df, future_test_df
    )