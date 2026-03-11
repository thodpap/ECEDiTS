from typing import List, Tuple, Union
import numpy as np
import pandas as pd
import re
from scipy import sparse
from sklearn.preprocessing import StandardScaler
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


def _encode_categorical_columns(
    block: pd.DataFrame,
    known_categories: dict = None,
    fit: bool = False,
) -> Tuple[sparse.csr_matrix, dict, List[str]]:
    """
    One-hot encode all CATEGORICAL_COLS with unknown-category handling.
    
    - If fit=True: discover all unique values per categorical column.
    - If fit=False: use provided known values; unseen values map to "unknown" bucket.
    
    Returns:
        (encoded_sparse_matrix, known_categories_map, categorical_feature_names)
    """
    known_categories = known_categories or {}

    if fit:
        known_categories = {
            col: sorted(block[col].dropna().astype(str).unique().tolist())
            for col in CATEGORICAL_COLS
        }
        for col, values in known_categories.items():
            print(f"∅ Discovered {len(values)} unique {col} values.")

    n = len(block)

    encoded_parts = []
    categorical_feature_names: List[str] = []

    for col in CATEGORICAL_COLS:
        known_values = known_categories.get(col, [])
        value_to_idx = {val: i for i, val in enumerate(known_values)}

        values = block[col].astype(str).tolist()
        row_indices = np.arange(n, dtype=np.int32)
        col_indices = np.array(
            [value_to_idx.get(v, len(known_values)) for v in values],
            dtype=np.int32,
        )
        data = np.ones(n, dtype=np.float32)

        encoded_col = sparse.csr_matrix(
            (data, (row_indices, col_indices)),
            shape=(n, len(known_values) + 1),
            dtype=np.float32,
        )
        encoded_parts.append(encoded_col)

        categorical_feature_names.extend([f"{col}_{v}" for v in known_values])
        categorical_feature_names.append(f"{col}_unknown")

    if encoded_parts:
        encoded = sparse.hstack(encoded_parts, format="csr").astype(np.float32)
    else:
        encoded = sparse.csr_matrix((n, 0), dtype=np.float32)

    return encoded, known_categories, categorical_feature_names



def parse_dataset(
    df: pd.DataFrame,
    args,
) -> Tuple[
    sparse.csr_matrix, np.ndarray,  # X_train, y_train
    sparse.csr_matrix, np.ndarray,  # X_val,   y_val
    sparse.csr_matrix, np.ndarray,  # X_future, y_future
    StandardScaler, StandardScaler, None,  # num_scaler, y_scaler, (no ohe)
    List[str], List[str],  # ohe_cols (empty), feature_names
    pd.DataFrame, pd.DataFrame, pd.DataFrame,  # train_df, val_df, future_test_df
    dict,  # known_categories
]:
    """Clean, split and *sparsely* encode the dataset with categorical features.

    - **No per‑row dense feature arrays** are stored in the DataFrames → far lower RAM.
    - Returns sparse CSR matrices (X_*) and scaled targets (y_*).
    - Splits data chronologically (oldest to newest) for temporal prediction:
      * First `cut` oldest jobs → train + validation
      * Remaining newest jobs → future test
      * Within train+val: oldest (1-validation_split) → train, newest validation_split → validation
    - Categorical columns are one-hot encoded; unknown values map to per-column "*_unknown" categories.
    - Still returns the individual transformers so you can save/ reload them.
    """

    # 1. Validate & clean raw power column --------------------------------
    
    required_cols = set(NUMERIC_COLS + [TARGET_RAW, "start_time"])
    missing = required_cols.difference(df.columns)
    
    if missing:
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}")

    print("∅ Reducing raw power column: if job uses multiple nodes, taking mean of power consumption…")
    df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)
    df.dropna(subset=NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"], inplace=True)

    # 2. Compute target column -----------------------------------------
    print(df[TARGET_RAW])
    df[TARGET_COL] = df[TARGET_RAW] #/ df["num_nodes_alloc"].clip(lower=1) 
    print("Target watts stats:\n", df[TARGET_COL].describe()[["min", "mean", "max"]])

    # 2b. Compute weighted job time (job duration × number of assigned cores/nodes) ---
    
    print("∅ Computing weighted job time (run_time * num_cores_req)…")
    #df['run_time'] = df['run_time'] * (df['num_nodes_req'].clip(lower=1))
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
    
    print("∅ Fitting feature transformers …")
    num_scaler = StandardScaler(with_mean=False)  # keep sparse compatibility

    # Fit numeric scaler
    num_scaler.fit(train_df[NUMERIC_COLS])
    
    # Fit categorical encoder on training data
    if CATEGORICAL_COLS:
        print(f"∅ Fitting categorical encoder for {', '.join(CATEGORICAL_COLS)}…")
    else:
        print("∅ No categorical columns configured; skipping categorical encoder fit.")

    _, known_categories, categorical_feature_cols = _encode_categorical_columns(train_df, fit=True)
    for col in CATEGORICAL_COLS:
        known_values = known_categories.get(col, [])
        print(f"   Known {col}: {known_values[:5]}{'...' if len(known_values) > 5 else ''}")

    feature_cols: List[str] = NUMERIC_COLS + categorical_feature_cols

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
        # Numeric features
        num = num_scaler.transform(block[NUMERIC_COLS]).astype(np.float32)
        num_sparse = sparse.csr_matrix(num)
        
        # Categorical features – use known values from training
        cat_sparse, _, _ = _encode_categorical_columns(block, known_categories=known_categories, fit=False)
        
        # Concatenate: [numeric | categorical]
        combined = sparse.hstack([num_sparse, cat_sparse], format='csr').astype(np.float32)
        return combined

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
        train_df, val_df, future_test_df,
        known_categories
    )