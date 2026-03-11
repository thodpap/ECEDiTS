# eval_future.py
import argparse
import numpy as np
import pandas as pd
from scipy import sparse
import torch
import matplotlib.pyplot as plt
from pathlib import Path
from typing import Optional, Tuple, Union, Dict

"""Evaluate a saved MLP bundle (``.pth``) on a CSV.

This script loads a trained ``mlp_power_predictor.pth`` bundle, runs it on the
"future" split produced by ``parse_dataset`` for the CSV you pass, and reports
per‑sample errors plus aggregate regression metrics.  Use ``--bundle`` to
select which ``.pth`` file to load.
"""

# --------------------- CONFIG ---------------------
BUNDLE_PATH = "mlp_power_predictor.pth"  # default; can be overridden via CLI
PRED_CSV_OUT = "future_predictions_with_errors.csv"

# bins for true-power categories in Watts
# Green: 0-10kW (light loads), Light Yellow: 10-50kW (medium loads), Red: 50kW+ (heavy loads)
BIN_EDGES = [0.0, 10000.0, 50000.0, float('inf')]
BIN_LABELS = ["green (0-10kW)", "yellow (10-50kW)", "red (50kW+)"]

# --------------------------------------------------

parser = argparse.ArgumentParser()
parser.add_argument("--csv", required=True, help="CSV with job traces")
parser.add_argument("--bundle", default=BUNDLE_PATH, help="Path to mlp_power_predictor.pth bundle")
parser.add_argument("--batch_size", type=int, default=512, help="Batch size for inference")
parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu", help="Device to use (cpu or cuda)")

args = parser.parse_args()
DEVICE = torch.device(args.device)
 # update global bundle path from CLI
BUNDLE_PATH = args.bundle
print(f"▶ Loading {args.csv}")
from constants import *  # NUMERIC_COLS, CATEGORICAL_COLS, TARGET_COL

raw_df = pd.read_csv(args.csv)


def _load_bundle(path: Union[str, Path]):
    b = torch.load(path, map_location=DEVICE)
    from power_mlp import PowerMLP
    mdl = PowerMLP(
        in_feats=len(b["feature_cols"]),
        hidden=b["hidden"],
        dropout=b["dropout"],
        use_batchnorm=b["use_batchnorm"],
    ).to(DEVICE)
    mdl.load_state_dict(b["model_state_dict"])
    mdl.eval()
    return b, mdl

def _reconstruct_transformers_from_bundle(bundle):
    """Reconstruct StandardScaler and OneHotEncoder from bundle."""
    from sklearn.preprocessing import StandardScaler, OneHotEncoder
    
    # Reconstruct numeric scaler
    num_scaler = StandardScaler(with_mean=False)
    num_scaler.mean_ = np.array([])  # not used since with_mean=False
    num_scaler.scale_ = np.array(bundle["numeric_scales"])
    num_scaler.var_ = np.array(bundle["numeric_scales"]) ** 2
    num_scaler.n_features_in_ = len(bundle["numeric_scales"])
    
    # Reconstruct target scaler
    target_scaler = StandardScaler()
    target_scaler.mean_ = np.array([bundle["target_mean"]])
    target_scaler.scale_ = np.array([bundle["target_scale"]])
    target_scaler.var_ = np.array([bundle["target_scale"]]) ** 2
    target_scaler.n_features_in_ = 1
    
    return num_scaler, target_scaler

def _transform_data_with_bundle(df: pd.DataFrame, bundle) -> Tuple[sparse.csr_matrix, np.ndarray]:
    """Transform raw dataframe using bundle's transformers and feature columns.
    
    Returns:
        X: sparse CSR matrix with same feature columns as training
        y: scaled target values
    """
    num_scaler, target_scaler = _reconstruct_transformers_from_bundle(bundle)
    
    # Clean and validate data
    use_nodes_categorical = ("nodes" in CATEGORICAL_COLS) or bool(bundle.get("use_nodes_categorical", False))

    required_cols = set(NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"])
    if use_nodes_categorical:
        required_cols.add("nodes")
    missing = required_cols.difference(df.columns)
    if missing:
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}")
    
    # Reduce power (handle list format)
    from dataset_transformation import _reduce_power, _extract_time_features, _encode_categorical_column
    df = df.copy()
    df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)
    df.dropna(subset=NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"], inplace=True)
    
    # Create target column
    df[TARGET_COL] = df[TARGET_RAW]
    
    # Extract time-based features
    df = _extract_time_features(df)
   
    # Transform numeric features
    num_transformed = num_scaler.transform(df[NUMERIC_COLS]).astype(np.float32)
    num_sp = sparse.csr_matrix(num_transformed)
    
    # Transform categorical features (user_id) using known_users from bundle
    from dataset_transformation import _encode_categorical_user_id
    known_users = bundle.get("known_users", [])
    known_hours = bundle.get("known_hours", [])
    known_days = bundle.get("known_days", [])
    known_nodes = bundle.get("known_nodes", [])
    
    if known_users:
        cat_user_sp, _ = _encode_categorical_user_id(df, known_users=known_users, fit=False)
    else:
        # Fallback: if no known_users in bundle, create empty categorical features
        cat_user_sp = sparse.csr_matrix((df.shape[0], 1), dtype=np.float32)
    
    # Encode hour_of_day and day_of_week
    if known_hours:
        cat_hour_sp, _ = _encode_categorical_column(df, 'hour_of_day', known_hours, fit=False)
    else:
        cat_hour_sp = sparse.csr_matrix((df.shape[0], 1), dtype=np.float32)
    
    if known_days:
        cat_day_sp, _ = _encode_categorical_column(df, 'day_of_week', known_days, fit=False)
    else:
        cat_day_sp = sparse.csr_matrix((df.shape[0], 1), dtype=np.float32)
    
    sparse_parts = [num_sp, cat_user_sp, cat_hour_sp, cat_day_sp]

    if use_nodes_categorical:
        from dataset_transformation import _encode_nodes_multi_hot
        cat_nodes_sp, _ = _encode_nodes_multi_hot(df, known_nodes=known_nodes, fit=False, col_name="nodes")
        sparse_parts.append(cat_nodes_sp)

    # Combine numeric and categorical: [numeric | user | hour | day | optional_nodes]
    X = sparse.hstack(sparse_parts, format="csr")
    
    # Scale target
    y = target_scaler.transform(df[[TARGET_COL]]).astype(np.float32).ravel()
    
    return X, y, df

def _ensure_numpy_2d(
    X: Union[pd.DataFrame, np.ndarray, sparse.csr_matrix],
    feature_order: Optional[list] = None,
) -> Tuple[Union[np.ndarray, sparse.csr_matrix], bool]:
    """
    Returns (X2d, is_sparse). If DataFrame, reorders columns to `feature_order`.
    Keeps CSR sparse as CSR. Ensures 2D shape for numpy arrays.
    """
    # DataFrame -> values in required order
    if isinstance(X, pd.DataFrame):
        if feature_order is None:
            raise ValueError("feature_order is required when X is a DataFrame.")
        missing = [c for c in feature_order if c not in X.columns]
        if missing:
            raise ValueError(f"X_future missing required columns: {missing}")
        X = X[feature_order]

        # If the DF columns are numeric + one-hot, they should be dense already.
        return X.to_numpy(dtype=np.float32, copy=False), False

    # SciPy sparse CSR
    if sparse.isspmatrix_csr(X):
        # assume already in the correct column order as during training
        return X.astype(np.float32, copy=False), True

    # NumPy array
    if isinstance(X, np.ndarray):
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        return X.astype(np.float32, copy=False), False

    raise TypeError("X must be a DataFrame, numpy array, or CSR sparse matrix.")

def _ensure_numpy_1d(y: Union[pd.Series, pd.DataFrame, np.ndarray, sparse.csr_matrix, sparse.csc_matrix, sparse.coo_matrix]) -> np.ndarray:
    if isinstance(y, pd.DataFrame):
        if y.shape[1] != 1:
            raise ValueError("y_future DataFrame must have exactly one column.")
        y = y.iloc[:, 0]
    if isinstance(y, pd.Series):
        return y.to_numpy(dtype=np.float32, copy=False).reshape(-1)
    if isinstance(y, np.ndarray):
        return y.astype(np.float32, copy=False).reshape(-1)
    if sparse.issparse(y):
        return y.toarray().astype(np.float32, copy=False).reshape(-1)
    raise TypeError("y must be a Series, 1-col DataFrame, numpy array, or sparse matrix.")

def predict_batch_streaming(
    X: Union[pd.DataFrame, np.ndarray, sparse.csr_matrix],
    bundle,
    mdl,
    batch_size: int = args.batch_size,
) -> np.ndarray:
    cols = bundle["feature_cols"]
    X2d, is_sparse = _ensure_numpy_2d(X, feature_order=cols if isinstance(X, pd.DataFrame) else None)

    n = X2d.shape[0]
    preds = np.empty(n, dtype=np.float32)

    for start in range(0, n, batch_size):
        end = min(start + batch_size, n)
        if is_sparse:
            # Slice CSR, then densify this batch only
            X_batch = X2d[start:end]
            X_dense = X_batch.toarray()
        else:
            X_dense = X2d[start:end]

        xt = torch.tensor(X_dense, dtype=torch.float32, device=DEVICE)
        with torch.no_grad():
            pred_norm = mdl(xt).cpu().numpy().reshape(-1)
        preds[start:end] = pred_norm

    # inverse normalization
    y_pred = preds * bundle["target_scale"] + bundle["target_mean"]
    return y_pred.astype(np.float32, copy=False)

def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    err = y_pred - y_true
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err**2)))
    ss_res = float(np.sum(err**2))
    ss_tot = float(np.sum((y_true - np.mean(y_true))**2))
    r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else float("nan")
    denom = np.where(y_true == 0, np.nan, y_true)
    mape = float(np.nanmean(np.abs(err / denom)) * 100.0)
    med_ae = float(np.median(np.abs(err)))
    return {"MAE": mae, "RMSE": rmse, "R2": r2, "MAPE_%": mape, "Median_AE": med_ae}

def label_bins_by_true_power(y_true: np.ndarray) -> np.ndarray:
    y_clip = np.clip(y_true, BIN_EDGES[0], BIN_EDGES[-1])
    return pd.cut(y_clip, bins=BIN_EDGES, labels=BIN_LABELS, include_lowest=True).astype(str)

def run_eval(
    X_future: Union[pd.DataFrame, np.ndarray, sparse.csr_matrix],
    y_future: Union[pd.Series, pd.DataFrame, np.ndarray, sparse.csr_matrix, sparse.csc_matrix, sparse.coo_matrix],
    batch_size: int = args.batch_size,
):
    bundle, mdl = _load_bundle(BUNDLE_PATH)
    y_true = _ensure_numpy_1d(y_future)
    # Convert normalized y_true to actual measurements
    y_true = y_true * bundle["target_scale"] + bundle["target_mean"]
    y_pred = predict_batch_streaming(X_future, bundle, mdl, batch_size=batch_size)
    err = y_pred - y_true
    abs_err = np.abs(err)

    # overall metrics
    metrics = regression_metrics(y_true, y_pred)
    print("\n=== Overall metrics (future set) ===")
    for k, v in metrics.items():
        print(f"{k:>10}: {v:,.3f}")

    # low/mid/high by fixed 0–2k bins
    bins = label_bins_by_true_power(y_true)
    
    # Calculate percentage error for each prediction
    # Handle division by zero: where y_true is 0, percentage error is undefined (use nan)
    pct_error = np.where(y_true != 0, (abs_err / y_true) * 100.0, np.nan)
    
    df = pd.DataFrame({
        "bin": bins,
        "y_true": y_true,
        "y_pred": y_pred,
        "error": err,
        "abs_error": abs_err,
        "pct_error": pct_error,  # percentage error (%)
    })

    mae_by_bin = df.groupby("bin", sort=False)["abs_error"].mean().reindex(BIN_LABELS)
    count_by_bin = df.groupby("bin", sort=False)["abs_error"].count().reindex(BIN_LABELS)
    print("\n=== Mean Absolute Error by bin (W) ===")
    print(mae_by_bin.to_string())
    print("\n=== Sample count by bin ===")
    print(count_by_bin.to_string())

    # save CSV
    df.to_csv(PRED_CSV_OUT, index=False)
    print(f"\nSaved predictions with errors → {PRED_CSV_OUT}")

    # ----------------- Plots -----------------
    # Color palette: Green (light load) → Light Yellow (medium) → Red (heavy)
    colors_bins = {
        "green (0-10kW)": "#27ae60",      # Dark green for light loads
        "yellow (10-50kW)": "#f1c40f",   # Light yellow for medium loads
        "red (50kW+)": "#e74c3c"         # Red for heavy loads
    }
    
    # 1) Pred vs True scatter (colored by bin)
    plt.figure(figsize=(10, 8))
    for bin_label in BIN_LABELS:
        mask = bins == bin_label
        plt.scatter(y_true[mask], y_pred[mask], s=15, alpha=0.6, 
                   label=f"{bin_label} (n={mask.sum()})", color=colors_bins[bin_label])
    lo = float(min(np.min(y_true), np.min(y_pred)))
    hi = float(max(np.max(y_true), np.max(y_pred)))
    plt.plot([lo, hi], [lo, hi], 'k--', linewidth=2, alpha=0.7, label="Perfect prediction")
    plt.xlabel("True Power (W)", fontsize=12, fontweight='bold')
    plt.ylabel("Predicted Power (W)", fontsize=12, fontweight='bold')
    plt.title("Predicted vs True Power (Future Set)\nColor: Green=Light | Yellow=Medium | Red=Heavy", fontsize=13, fontweight='bold')
    plt.legend(loc='upper left', fontsize=10)
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    plt.show()

    # 2) Signed error histogram
    plt.figure(figsize=(10, 6))
    plt.hist(err, bins=50, color="#3498db", alpha=0.7, edgecolor="black", linewidth=1.2)
    plt.xlabel("Signed Error (W)", fontsize=12, fontweight='bold')
    plt.ylabel("Frequency", fontsize=12, fontweight='bold')
    plt.title("Error Distribution (Positive=Overprediction | Negative=Underprediction)", fontsize=13, fontweight='bold')
    plt.axvline(x=0, color="red", linestyle="--", linewidth=2.5, label="Zero Error", alpha=0.8)
    plt.axvline(x=np.mean(err), color="green", linestyle="--", linewidth=2.5, label=f"Mean Error={np.mean(err):.1f}W", alpha=0.8)
    plt.legend(fontsize=10)
    plt.grid(axis='y', alpha=0.3)
    plt.tight_layout()
    plt.show()

    # 3) Absolute error histogram
    plt.figure(figsize=(10, 6))
    plt.hist(abs_err, bins=50, color="#9b59b6", alpha=0.7, edgecolor="black", linewidth=1.2)
    plt.xlabel("Absolute Error (W)", fontsize=12, fontweight='bold')
    plt.ylabel("Frequency", fontsize=12, fontweight='bold')
    plt.title("Absolute Error Distribution (MAE={:.1f}W)".format(np.mean(abs_err)), fontsize=13, fontweight='bold')
    plt.axvline(x=np.median(abs_err), color="red", linestyle="--", linewidth=2.5, label=f"Median={np.median(abs_err):.1f}W", alpha=0.8)
    plt.legend(fontsize=10)
    plt.grid(axis='y', alpha=0.3)
    plt.tight_layout()
    plt.show()

    # 4) MAE by bin (bar)
    plt.figure(figsize=(10, 6))
    bar_colors = [colors_bins[label] for label in BIN_LABELS]
    plt.bar(range(len(BIN_LABELS)), mae_by_bin.values, color=bar_colors, alpha=0.85, edgecolor="black", linewidth=2)
    plt.xticks(range(len(BIN_LABELS)), BIN_LABELS, rotation=0)
    plt.xlabel("Workload Category", fontsize=12, fontweight='bold')
    plt.ylabel("Mean Absolute Error (W)", fontsize=12, fontweight='bold')
    plt.title("Prediction Error by Power Category\n(Green: Light ≤10kW | Yellow: Medium 10-50kW | Red: Heavy >50kW)", fontsize=13, fontweight='bold')
    plt.grid(axis='y', alpha=0.3, linestyle='--')
    # Add value labels on bars
    for i, v in enumerate(mae_by_bin.values):
        plt.text(i, v, f'{v:.0f}W', ha='center', va='bottom', fontweight='bold')
    plt.tight_layout()
    plt.show()

    # 5) Boxplot of abs error per bin
    plt.figure(figsize=(10, 6))
    data = [df.loc[df["bin"] == b, "abs_error"].values for b in BIN_LABELS]
    bp = plt.boxplot(data, labels=BIN_LABELS, showfliers=False, patch_artist=True, widths=0.6)
    for patch, label in zip(bp["boxes"], BIN_LABELS):
        patch.set_facecolor(colors_bins[label])
        patch.set_alpha(0.75)
        patch.set_linewidth(1.5)
    for whisker in bp["whiskers"]:
        whisker.set(linewidth=1.5, color='black')
    for median in bp["medians"]:
        median.set(color="darkblue", linewidth=2.5)
    plt.xlabel("Workload Category", fontsize=12, fontweight='bold')
    plt.ylabel("Absolute Error (W)", fontsize=12, fontweight='bold')
    plt.title("Error Spread by Power Category\n(Box: IQ Range | Whiskers: Min-Max | Line: Median)", fontsize=13, fontweight='bold')
    plt.grid(axis='y', alpha=0.3, linestyle='--')
    # Add count annotations
    for i, (b, count) in enumerate(zip(BIN_LABELS, count_by_bin)):
        plt.text(i+1, plt.gca().get_ylim()[1]*0.95, f'n={int(count)}', ha='center', fontsize=9, style='italic')
    plt.tight_layout()
    plt.show()

    # 6) Percentage error by power category (bonus)
    plt.figure(figsize=(10, 6))
    pct_data = [df.loc[df["bin"] == b, "pct_error"].dropna().values for b in BIN_LABELS]
    bp2 = plt.boxplot(pct_data, labels=BIN_LABELS, showfliers=False, patch_artist=True, widths=0.6)
    for patch, label in zip(bp2["boxes"], BIN_LABELS):
        patch.set_facecolor(colors_bins[label])
        patch.set_alpha(0.75)
        patch.set_linewidth(1.5)
    for whisker in bp2["whiskers"]:
        whisker.set(linewidth=1.5, color='black')
    for median in bp2["medians"]:
        median.set(color="darkblue", linewidth=2.5)
    plt.xlabel("Workload Category", fontsize=12, fontweight='bold')
    plt.ylabel("Percentage Error (%)", fontsize=12, fontweight='bold')
    plt.title("Relative Error by Power Category\n(More important for comparing across different scales)", fontsize=13, fontweight='bold')
    plt.grid(axis='y', alpha=0.3, linestyle='--')
    plt.tight_layout()
    plt.show()

# ----------------- Usage -----------------
# Load bundle first to get transformers
bundle, _ = _load_bundle(BUNDLE_PATH)

# Transform raw data using bundle's transformers
X_future, y_future, _ = _transform_data_with_bundle(raw_df, bundle)

run_eval(X_future, y_future)  # works if X_future is DataFrame / np.ndarray / csr_matrix