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
    - Still returns the individual transformers so you can save/ reload them.
    """

    # ------------------------------------------------------------------
    # 1. Validate & clean raw power column --------------------------------
    required_cols = set(NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"])
    missing = required_cols.difference(df.columns)
    if missing:
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}")

    print("  ∅ Reducing raw power column …")
    df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)
    df.dropna(subset=NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"], inplace=True)

    # 2. Compute per‑node target -----------------------------------------
    df[TARGET_COL] = df[TARGET_RAW] / df["num_nodes_alloc"].clip(lower=1)
    print("Target watts stats:\n", df[TARGET_COL].describe()[["min", "mean", "max"]])

    # 3. Time‑order -------------------------------------------------------
    print("  ∅ Time‑ordering by start_time …")
    df["start_time"] = pd.to_datetime(df["start_time"])
    df.sort_values("start_time", inplace=True)
    df.reset_index(drop=True, inplace=True)

    # 4. Train / val / future split --------------------------------------
    n_total = len(df)
    cut_idx = int(args.cut * n_total)
    # Shuffle before splitting to make it random
    df_shuffled = df.sample(frac=1, random_state=args.seed if hasattr(args, "seed") else 42).reset_index(drop=True)
    # Randomly select train+val and future sets
    train_val_indices = df_shuffled.sample(n=cut_idx, random_state=args.seed if hasattr(args, "seed") else 42).index
    future_test_indices = df_shuffled.index.difference(train_val_indices)
    train_val_df = df_shuffled.loc[train_val_indices].copy()
    future_test_df = df_shuffled.loc[future_test_indices].copy()

    # Randomly split train and val
    train_df, val_df = train_test_split(
        train_val_df,
        test_size=args.validation_split,
        random_state=args.seed if hasattr(args, "seed") else 42,
        shuffle=True,
    )
    train_df = train_df.copy()
    val_df = val_df.copy()

    print(f"Rows total={n_total}  train={len(train_df)}  val={len(val_df)}  future={len(future_test_df)}")

    # ------------------------------------------------------------------
    # 5. Fit feature transformers (sparse‑friendly) ----------------------
    print("  ∅ Fitting feature transformers …")
    num_scaler = StandardScaler(with_mean=False)  # keep sparse compatibility
    cat_ohe = OneHotEncoder(handle_unknown="ignore", dtype=np.float32, sparse=True)

    # Fit numeric & categorical separately to avoid densifying cat part
    num_scaler.fit(train_df[NUMERIC_COLS])
    cat_ohe.fit(train_df[CATEGORICAL_COLS].astype(str))

    ohe_feature_names: List[str] = cat_ohe.get_feature_names_out(CATEGORICAL_COLS).tolist()
    feature_cols: List[str] = NUMERIC_COLS + ohe_feature_names

    # ------------------------------------------------------------------
    # 6. Fit target scaler ----------------------------------------------
    print("  ∅ Fitting target scaler …")
    y_scaler = StandardScaler()
    y_scaler.fit(train_df[[TARGET_COL]])

    # ------------------------------------------------------------------
    # 7. Helper to build sparse feature matrices ------------------------
    def _build_features(block: pd.DataFrame) -> sparse.csr_matrix:
        num = num_scaler.transform(block[NUMERIC_COLS]).astype(np.float32)
        num_sp = sparse.csr_matrix(num)
        cat_sp = cat_ohe.transform(block[CATEGORICAL_COLS].astype(str))
        return sparse.hstack([num_sp, cat_sp], format="csr")

    # ------------------------------------------------------------------
    # 8. Transform splits -------------------------------------------------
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