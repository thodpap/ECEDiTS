from typing import List, Tuple, Union
import numpy as np
import pandas as pd
import re
from scipy import sparse
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.model_selection import train_test_split

from constants import *  # NUMERIC_COLS, CATEGORICAL_COLS, TARGET_RAW, TARGET_COL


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
    StandardScaler, StandardScaler, OneHotEncoder,
    List[str], List[str],  # ohe_feature_names, full_feature_names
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
    
    required_cols = set(NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"])
    missing = required_cols.difference(df.columns)
    
    if missing:
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}")

    print("∅ Reducing raw power column: if job uses multiple nodes, taking mean of power consumption…")
    df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)
    df.dropna(subset=NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"], inplace=True)

    # 2. Compute target column -----------------------------------------
    print(df[TARGET_RAW])
    df[TARGET_COL] = df[TARGET_RAW] #/ df["num_nodes_alloc"].clip(lower=1) #THIS IS DANGEROUS WE HAVE ALREADY CALCULATED THE MEAN POWER
    print("Target watts stats:\n", df[TARGET_COL].describe()[["min", "mean", "max"]])

    # 2b. Compute weighted job time (job duration × number of assigned cores/nodes) ---
    
    print("∅ Computing weighted job time (run_time * num_cores_req)…")
    # df['run_time'] = df['run_time'] * (df['num_cores_req'].clip(lower=1))
    print("Weighted job time stats:\n", df['run_time'].describe()[["min", "mean", "max"]])
    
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

    # 6. Fit feature transformers (sparse‑friendly) ----------------------
    
    print("∅ Fitting feature transformers …")
    num_scaler = StandardScaler(with_mean=False)  # keep sparse compatibility
    cat_ohe = OneHotEncoder(handle_unknown="ignore", dtype=np.float32)

    # Fit numeric & categorical separately to avoid densifying cat part
    num_scaler.fit(train_df[NUMERIC_COLS])
    cat_ohe.fit(train_df[CATEGORICAL_COLS].astype(str))

    ohe_feature_names: List[str] = cat_ohe.get_feature_names_out(CATEGORICAL_COLS).tolist()
    feature_cols: List[str] = NUMERIC_COLS + ohe_feature_names

    # 7. Fit target scaler -----------------------------------------------
    
    print("∅ Fitting target scaler …")
    y_scaler = StandardScaler()
    y_scaler.fit(train_df[[TARGET_COL]])

    # 8. Helper to build sparse feature matrices -------------------------
    
    def _build_features(block: pd.DataFrame) -> sparse.csr_matrix:
        num = num_scaler.transform(block[NUMERIC_COLS]).astype(np.float32)
        num_sp = sparse.csr_matrix(num)
        cat_sp = cat_ohe.transform(block[CATEGORICAL_COLS].astype(str))
        return sparse.hstack([num_sp, cat_sp], format="csr")

    # 9. Transform splits -------------------------------------------------
    
    X_train = _build_features(train_df)
    X_val   = _build_features(val_df)
    X_future = _build_features(future_test_df)

    y_train = y_scaler.transform(train_df[[TARGET_COL]]).astype(np.float32).ravel()
    y_val   = y_scaler.transform(val_df[[TARGET_COL]]).astype(np.float32).ravel()
    y_future = y_scaler.transform(future_test_df[[TARGET_COL]]).astype(np.float32).ravel()

    return (
        X_train, y_train,
        X_val, y_val,
        X_future, y_future,
        num_scaler, y_scaler, cat_ohe,
        ohe_feature_names, feature_cols,
        train_df, val_df, future_test_df
    )
