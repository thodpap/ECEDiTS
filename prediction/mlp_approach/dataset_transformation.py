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

    # ---------------------------------------------------------------------
    
    # 1. Validate & clean raw power column --------------------------------
    
    required_cols = set(NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"])
    missing = required_cols.difference(df.columns)
    
    if missing:
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}")

    print("∅ Reducing raw power column so if the job uses multiple nodes , i take the mean of the power consumption of all in the list…")
    df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)
    df.dropna(subset=NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"], inplace=True)

    # 2. Compute per‑node target -----------------------------------------
    print(df[TARGET_RAW])
    df[TARGET_COL] = df[TARGET_RAW] #/ df["num_nodes_alloc"].clip(lower=1) #THIS IS DANGEROUS WE HAVE ALREADY CALCULATED THE MEAN POWER
    print("Target watts stats:\n", df[TARGET_COL].describe()[["min", "mean", "max"]])

    # 2b. Compute weighted job time (job duration × number of assigned nodes) ---
    if 'run_time' in df.columns and 'num_nodes_alloc' in df.columns:
        print("∅ Computing weighted job time (run_time * num_nodes_alloc)…")
        df['run_time'] = df['run_time'] * ((df['num_cores_req'].clip(lower=1)/16) + df['num_gpus_req'])   # 16 is the number of cores each cpu has in macroni hpc 
        print("Weighted job time stats:\n", df['run_time'].describe()[["min", "mean", "max"]])
    elif 'run_time' in df.columns:
        print("⚠ run_time column found but num_nodes_alloc not found. Using run_time as-is.")
        df['run_time'] = df['run_time']
    else:
        print("⚠ run_time column not found in dataset. Skipping weighted time computation.")

    # 3. Time‑order ------------------------------------------------------
    
    print("∅ Time‑ordering by start_time …")
    df["start_time"] = pd.to_datetime(df["start_time"])
    print("the start time parsed as:", df["start_time"])
    df.sort_values("start_time", inplace=True)
    df.reset_index(drop=True, inplace=True)

    # 4. Train / val / future split with optional balanced sampling -------
    
    n_total = len(df)
    cut_idx = int(args.cut * n_total)
    
    # Check if balanced sampling is requested
    use_balanced_sampling = getattr(args, 'balanced_sampling', False)
    
    if use_balanced_sampling:
        print("∅ Using balanced sampling: creating ranges with 500 jobs each, then equal sampling from all ranges…")
        jobs_per_range = 100  # Each range contains 100 jobs
        
        # Sort by power
        df_sorted = df.sort_values(TARGET_RAW).reset_index(drop=True)
        
        # Assign range ID based on position: first 500 jobs = range 0, next 500 = range 1, etc.
        df_sorted['power_range_id'] = df_sorted.index // jobs_per_range
        
        num_ranges = df_sorted['power_range_id'].max() + 1
        print(f"   Created {num_ranges} ranges with {jobs_per_range} jobs each (sorted by power)")
        
        # Calculate equal samples per range to reach cut_idx total
        equal_per_range = cut_idx // num_ranges
        print(f"   Target cut: {cut_idx} rows")
        print(f"   Sampling equal {equal_per_range} rows from each of {num_ranges} ranges…")
        
        train_val_indices = []
        
        # Sample equal amount from each range
        for range_id in range(num_ranges):
            range_data = df_sorted[df_sorted['power_range_id'] == range_id]
            min_power = range_data[TARGET_RAW].min()
            max_power = range_data[TARGET_RAW].max()
            
            # Sample up to equal_per_range, or all available if fewer
            sample_size = min(equal_per_range, len(range_data))
            if sample_size > 0:
                sampled = range_data.sample(
                    n=sample_size,
                    random_state=args.seed if hasattr(args, "seed") else 42
                )
                train_val_indices.extend(sampled.index.tolist())
                print(f"   Range {range_id} ({min_power:.0f}-{max_power:.0f}W): sampled {sample_size} / {len(range_data)}")
        
        # Get original indices back
        train_val_mask = df_sorted.index.isin(train_val_indices)
        train_val_df = df_sorted[train_val_mask].drop(columns=['power_range_id']).copy()
        future_test_df = df_sorted[~train_val_mask].drop(columns=['power_range_id']).copy()
        
        print(f"   Total selected for train+val: {len(train_val_df)}")
    else:
        # Original random sampling approach (completely random)
        print("∅ Using random sampling (no balancing)…")
        df_shuffled = df.sample(frac=1, random_state=args.seed if hasattr(args, "seed") else 42).reset_index(drop=True)
        # Randomly select train+val and future sets
        train_val_indices = df_shuffled.sample(n=cut_idx, random_state=args.seed if hasattr(args, "seed") else 42).index
        future_test_indices = df_shuffled.index.difference(train_val_indices)
        train_val_df = df_shuffled.loc[train_val_indices].copy()
        future_test_df = df_shuffled.loc[future_test_indices].copy()

    # Randomly split train and val
    if use_balanced_sampling:
        # Add power_range_id back for stratification
        jobs_per_range = 100
        train_val_df['power_range_id'] = (train_val_df.index // jobs_per_range)
        
        # Stratify by power range to maintain balance
        print("∅ Stratifying train/val split to maintain power range balance…")
        
        # Check which ranges have enough samples for stratification (need at least 2)
        range_counts = train_val_df['power_range_id'].value_counts()
        stratifiable_ranges = range_counts[range_counts >= 2].index.tolist()
        non_stratifiable_ranges = range_counts[range_counts < 2].index.tolist()
        
        print(f"   Ranges with ≥2 samples (stratifiable): {len(stratifiable_ranges)}")
        print(f"   Ranges with <2 samples (random split): {len(non_stratifiable_ranges)}")
        
        # Separate stratifiable and non-stratifiable data
        stratifiable_df = train_val_df[train_val_df['power_range_id'].isin(stratifiable_ranges)].copy()
        non_stratifiable_df = train_val_df[~train_val_df['power_range_id'].isin(stratifiable_ranges)].copy()
        
        # Split stratifiable data with stratification
        if len(stratifiable_df) > 0:
            train_strat, val_strat = train_test_split(
                stratifiable_df,
                test_size=args.validation_split,
                random_state=args.seed if hasattr(args, "seed") else 42,
                shuffle=True,
                stratify=stratifiable_df['power_range_id']
            )
        else:
            train_strat, val_strat = pd.DataFrame(), pd.DataFrame()
        
        # Split non-stratifiable data randomly
        if len(non_stratifiable_df) > 0:
            train_non_strat, val_non_strat = train_test_split(
                non_stratifiable_df,
                test_size=args.validation_split,
                random_state=args.seed if hasattr(args, "seed") else 42,
                shuffle=True
            )
        else:
            train_non_strat, val_non_strat = pd.DataFrame(), pd.DataFrame()
        
        # Combine both
        train_df = pd.concat([train_strat, train_non_strat], ignore_index=True).drop(columns=['power_range_id']).copy()
        val_df = pd.concat([val_strat, val_non_strat], ignore_index=True).drop(columns=['power_range_id']).copy()
    else:
        # Original random split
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
    
    print("∅ Fitting feature transformers …")
    num_scaler = StandardScaler(with_mean=False)  # keep sparse compatibility
    cat_ohe = OneHotEncoder(handle_unknown="ignore", dtype=np.float32)

    # Fit numeric & categorical separately to avoid densifying cat part
    num_scaler.fit(train_df[NUMERIC_COLS])
    cat_ohe.fit(train_df[CATEGORICAL_COLS].astype(str))

    ohe_feature_names: List[str] = cat_ohe.get_feature_names_out(CATEGORICAL_COLS).tolist()
    feature_cols: List[str] = NUMERIC_COLS + ohe_feature_names

    # ------------------------------------------------------------------
    
    # 6. Fit target scaler ----------------------------------------------
    
    print("∅ Fitting target scaler …")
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