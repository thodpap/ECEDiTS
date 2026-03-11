from typing import List, Tuple, Union
import numpy as np
import pandas as pd
import re
from scipy import sparse
from sklearn.preprocessing import StandardScaler

from constants import NUMERIC_COLS, CATEGORICAL_COLS, TARGET_RAW, TARGET_COL


def _reduce_power(x: Union[str, float, int]):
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
    known_categories = known_categories or {}

    if fit:
        known_categories = {
            col: sorted(block[col].dropna().astype(str).unique().tolist())
            for col in CATEGORICAL_COLS
        }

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
    cut: float,
    validation_split: float,
    target_scaling: bool,
):
    required_cols = set(NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"])
    missing = required_cols.difference(df.columns)
    if missing:
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}")

    df = df.copy()
    df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)
    df.dropna(subset=NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"], inplace=True)

    df[TARGET_COL] = df[TARGET_RAW]
    df["start_time"] = pd.to_datetime(df["start_time"])
    df.sort_values("start_time", inplace=True)
    df.reset_index(drop=True, inplace=True)

    n_total = len(df)
    cut_idx = int(cut * n_total)

    train_val_df = df.iloc[:cut_idx].copy()
    future_test_df = df.iloc[cut_idx:].copy()

    train_val_size = len(train_val_df)
    train_size = int(train_val_size * (1 - validation_split))

    train_df = train_val_df.iloc[:train_size].copy()
    val_df = train_val_df.iloc[train_size:].copy()

    num_scaler = StandardScaler(with_mean=False)
    num_scaler.fit(train_df[NUMERIC_COLS])

    _, known_categories, categorical_feature_cols = _encode_categorical_columns(train_df, fit=True)
    feature_cols: List[str] = NUMERIC_COLS + categorical_feature_cols

    if target_scaling:
        y_scaler = StandardScaler()
        y_scaler.fit(train_df[[TARGET_COL]])
    else:
        y_scaler = None

    def _build_features(block: pd.DataFrame) -> sparse.csr_matrix:
        num = num_scaler.transform(block[NUMERIC_COLS]).astype(np.float32)
        num_sparse = sparse.csr_matrix(num)
        cat_sparse, _, _ = _encode_categorical_columns(block, known_categories=known_categories, fit=False)
        return sparse.hstack([num_sparse, cat_sparse], format="csr").astype(np.float32)

    X_train = _build_features(train_df)
    X_val = _build_features(val_df)
    X_future = _build_features(future_test_df)

    if y_scaler is not None:
        y_train = y_scaler.transform(train_df[[TARGET_COL]]).astype(np.float32).ravel()
        y_val = y_scaler.transform(val_df[[TARGET_COL]]).astype(np.float32).ravel()
        y_future = y_scaler.transform(future_test_df[[TARGET_COL]]).astype(np.float32).ravel()
    else:
        y_train = train_df[TARGET_COL].to_numpy(dtype=np.float32)
        y_val = val_df[TARGET_COL].to_numpy(dtype=np.float32)
        y_future = future_test_df[TARGET_COL].to_numpy(dtype=np.float32)

    return (
        X_train,
        y_train,
        X_val,
        y_val,
        X_future,
        y_future,
        num_scaler,
        y_scaler,
        feature_cols,
        train_df,
        val_df,
        future_test_df,
        known_categories,
    )
