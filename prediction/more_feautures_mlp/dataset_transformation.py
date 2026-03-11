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


def _extract_time_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Extract categorical time features from start_time column.
    
    Creates:
    - hour_of_day: Hour when job starts (0-23) - captures cooling/temperature patterns
    - day_of_week: Day of week (0=Mon, 6=Sun) - captures weekday vs weekend patterns
    """
    df = df.copy()
    
    # Parse start_time as datetime
    df['start_time_parsed'] = pd.to_datetime(df['start_time'])
    
    # Extract hour of day (0-23)
    df['hour_of_day'] = df['start_time_parsed'].dt.hour.astype(str)
    
    # Extract day of week (0=Monday, 6=Sunday)
    df['day_of_week'] = df['start_time_parsed'].dt.dayofweek.astype(str)
    
    return df


def _encode_categorical_user_id(
    block: pd.DataFrame,
    known_users: List[str] = None,
    fit: bool = False,
) -> Tuple[sparse.csr_matrix, List[str]]:
    """
    One-hot encode user_id with unknown-user handling.
    
    - If fit=True: discover all unique users in 'block', create known_users list.
    - If fit=False: use provided known_users; any user not in list → "unknown" category.
    
    Returns:
        (encoded_sparse_matrix, known_users_list)
    """
    if fit:
        known_users = sorted(block["user_id"].dropna().unique().astype(str).tolist())
        print(f"∅ Discovered {len(known_users)} unique users.")
    
    known_users = known_users or []
    
    # Map each user to index; unknown users → index -1 (for "unknown" column)
    user_to_idx = {uid: i for i, uid in enumerate(known_users)}
    
    # Create one-hot matrix: columns = [user_1, user_2, ..., user_N, unknown]
    n = len(block)
    n_cols = len(known_users) + 1  # +1 for "unknown"
    
    row_indices, col_indices, data = [], [], []
    
    for idx, uid in enumerate(block["user_id"].astype(str)):
        if uid in user_to_idx:
            col_idx = user_to_idx[uid]
        else:
            col_idx = len(known_users)  # "unknown" column
        
        row_indices.append(idx)
        col_indices.append(col_idx)
        data.append(1.0)
    
    encoded = sparse.csr_matrix(
        (data, (row_indices, col_indices)),
        shape=(n, n_cols),
        dtype=np.float32
    )
    
    return encoded, known_users


def _encode_categorical_column(
    block: pd.DataFrame,
    col_name: str,
    known_values: List[str] = None,
    fit: bool = False,
) -> Tuple[sparse.csr_matrix, List[str]]:
    """
    One-hot encode a categorical column with unknown-value handling.
    
    - If fit=True: discover all unique values in 'block', create known_values list.
    - If fit=False: use provided known_values; any value not in list → "unknown" category.
    
    Returns:
        (encoded_sparse_matrix, known_values_list)
    """
    if fit:
        known_values = sorted(block[col_name].dropna().unique().astype(str).tolist())
        print(f"∅ Discovered {len(known_values)} unique values for {col_name}.")
    
    known_values = known_values or []
    
    # Map each value to index; unknown values → last column
    val_to_idx = {val: i for i, val in enumerate(known_values)}
    
    # Create one-hot matrix: columns = [val_1, val_2, ..., val_N, unknown]
    n = len(block)
    n_cols = len(known_values) + 1  # +1 for "unknown"
    
    row_indices, col_indices, data = [], [], []
    
    for idx, val in enumerate(block[col_name].astype(str)):
        if val in val_to_idx:
            col_idx = val_to_idx[val]
        else:
            col_idx = len(known_values)  # "unknown" column
        
        row_indices.append(idx)
        col_indices.append(col_idx)
        data.append(1.0)
    
    encoded = sparse.csr_matrix(
        (data, (row_indices, col_indices)),
        shape=(n, n_cols),
        dtype=np.float32
    )
    
    return encoded, known_values


def _parse_nodes_list(value: Union[str, float, int, list, tuple, np.ndarray]) -> List[str]:
    """Parse a nodes allocation value into individual node tokens.

    Supports values like:
    - "[123 456 789]"
    - "[123, 456, 789]"
    - "123 456 789"
    - list/tuple/ndarray values
    """
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return []

    if isinstance(value, (list, tuple, np.ndarray)):
        tokens = [str(item).strip() for item in value if str(item).strip()]
        return list(dict.fromkeys(tokens))

    text = str(value).strip()
    if not text or text.lower() == "nan":
        return []

    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1]

    text = re.sub(r"[,;]", " ", text)
    tokens = [tok.strip("'\" ") for tok in text.split() if tok.strip("'\" ")]
    return list(dict.fromkeys(tokens))


def _encode_nodes_multi_hot(
    block: pd.DataFrame,
    known_nodes: List[str] = None,
    fit: bool = False,
    col_name: str = "nodes",
) -> Tuple[sparse.csr_matrix, List[str]]:
    """Multi-hot encode allocated nodes from list-like strings.

    - If fit=True: discover all node ids in training data.
    - If fit=False: use provided known_nodes; unseen nodes activate "unknown" column.
    """
    parsed_nodes = block[col_name].apply(_parse_nodes_list)

    if fit:
        discovered = set()
        for row_nodes in parsed_nodes:
            discovered.update(row_nodes)
        known_nodes = sorted(discovered)
        print(f"∅ Discovered {len(known_nodes)} unique nodes from {col_name}.")

    known_nodes = known_nodes or []
    node_to_idx = {node_id: idx for idx, node_id in enumerate(known_nodes)}

    n_rows = len(block)
    n_cols = len(known_nodes) + 1  # +1 for unknown bucket

    row_indices, col_indices, data = [], [], []

    for row_idx, row_nodes in enumerate(parsed_nodes):
        has_known = False
        has_unknown = False

        for node_id in row_nodes:
            if node_id in node_to_idx:
                row_indices.append(row_idx)
                col_indices.append(node_to_idx[node_id])
                data.append(1.0)
                has_known = True
            else:
                has_unknown = True

        if has_unknown or not has_known:
            row_indices.append(row_idx)
            col_indices.append(len(known_nodes))
            data.append(1.0)

    encoded = sparse.csr_matrix(
        (data, (row_indices, col_indices)),
        shape=(n_rows, n_cols),
        dtype=np.float32,
    )

    return encoded, known_nodes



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
    List[str],  # known_users
    List[str],  # known_hours
    List[str],  # known_days
    List[str],  # known_nodes
]:
    """Clean, split and *sparsely* encode the dataset with categorical user_id.

    - **No per‑row dense feature arrays** are stored in the DataFrames → far lower RAM.
    - Returns sparse CSR matrices (X_*) and scaled targets (y_*).
    - Splits data chronologically (oldest to newest) for temporal prediction:
      * First `cut` oldest jobs → train + validation
      * Remaining newest jobs → future test
      * Within train+val: oldest (1-validation_split) → train, newest validation_split → validation
    - User_id is one-hot encoded; unknown users map to "user_unknown" category.
    - Still returns the individual transformers so you can save/ reload them.
    """

    # 1. Validate & clean raw power column --------------------------------
    
    use_nodes_categorical = "nodes" in CATEGORICAL_COLS

    required_cols = set(NUMERIC_COLS + [TARGET_RAW, "start_time"])
    if use_nodes_categorical:
        required_cols.add("nodes")
    missing = required_cols.difference(df.columns)
    
    if missing:
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}")

    print("∅ Reducing raw power column: if job uses multiple nodes, taking mean of power consumption…")
    df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)
    df.dropna(subset=NUMERIC_COLS + [TARGET_RAW, "start_time"], inplace=True)

    # 1b. Extract time-based categorical features ----------------------
    print("∅ Extracting time-based features from start_time…")
    df = _extract_time_features(df)
    print(f"   Added: hour_of_day (0-23), day_of_week (0=Mon, 6=Sun)")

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
    
    # Fit categorical encoders on training data
    print("∅ Fitting categorical encoders…")
    _, known_users = _encode_categorical_user_id(train_df, fit=True)
    print(f"   Known users: {known_users[:5]}{'...' if len(known_users) > 5 else ''}")
    
    _, known_hours = _encode_categorical_column(train_df, 'hour_of_day', fit=True)
    print(f"   Known hours: {known_hours}")
    
    _, known_days = _encode_categorical_column(train_df, 'day_of_week', fit=True)
    print(f"   Known days: {known_days} (0=Mon, 6=Sun)")

    known_nodes: List[str] = []
    if use_nodes_categorical:
        _, known_nodes = _encode_nodes_multi_hot(train_df, fit=True, col_name="nodes")
        print(f"   Known nodes: {len(known_nodes)}")

    # Build feature column names
    node_feature_cols = [f"node_{node_id}" for node_id in known_nodes] + ["node_unknown"] if use_nodes_categorical else []
    feature_cols: List[str] = (
        NUMERIC_COLS + 
        [f"user_{uid}" for uid in known_users] + ["user_unknown"] +
        [f"hour_{h}" for h in known_hours] + ["hour_unknown"] +
        [f"day_{d}" for d in known_days] + ["day_unknown"] +
        node_feature_cols
    )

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
        
        # Categorical features (user_id) – use known_users from training
        cat_user_sparse, _ = _encode_categorical_user_id(block, known_users=known_users, fit=False)
        
        # Categorical features (hour_of_day, day_of_week)
        cat_hour_sparse, _ = _encode_categorical_column(block, 'hour_of_day', known_hours, fit=False)
        cat_day_sparse, _ = _encode_categorical_column(block, 'day_of_week', known_days, fit=False)
        
        sparse_parts = [num_sparse, cat_user_sparse, cat_hour_sparse, cat_day_sparse]

        if use_nodes_categorical:
            cat_nodes_sparse, _ = _encode_nodes_multi_hot(block, known_nodes=known_nodes, fit=False, col_name="nodes")
            sparse_parts.append(cat_nodes_sparse)

        # Concatenate: [numeric | user | hour | day | optional_nodes]
        combined = sparse.hstack(sparse_parts, format='csr').astype(np.float32)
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
        known_users,  # for inference
        known_hours,  # for inference
        known_days,   # for inference
        known_nodes   # for inference
    )