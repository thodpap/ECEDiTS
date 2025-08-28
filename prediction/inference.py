# eval_future.py
import argparse
import numpy as np
import pandas as pd
from scipy import sparse
import torch
import matplotlib.pyplot as plt
from pathlib import Path
from typing import Optional, Tuple, Union, Dict

# --------------------- CONFIG ---------------------
BUNDLE_PATH = "mlp_power_predictor.pth"  # <- point to your actual .pth
PRED_CSV_OUT = "future_predictions_with_errors.csv"

# bins for true-power categories (low/mid/high) in Watts
BIN_EDGES = [0.0, 600.0, 1200.0, 2000.0]
BIN_LABELS = ["low", "mid", "high"]

# --------------------------------------------------

parser = argparse.ArgumentParser()
parser.add_argument("--csv", required=True, help="CSV with job traces")
parser.add_argument("--hidden", type=int, default=128, help="MLP hidden width")
parser.add_argument("--dropout", type=float, default=0.3, help="dropout prob (0 = off)")
parser.add_argument("--use_batchnorm", action="store_true", help="insert BatchNorm layers")
parser.add_argument("--epochs", type=int, default=300)
parser.add_argument("--cut", type=float, default=0.3, help="We are splitting into cut and (1-cut) the dataset. We train on the cut part")
parser.add_argument("--patience", type=int, default=15, help="early‑stopping patience (epochs)")
parser.add_argument("--batch_size", type=int, default=1024)
parser.add_argument("--learning_rate", type=float, default=1e-4)
parser.add_argument("--weight_decay", type=float, default=1e-5, help="L2 regularization")
parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
parser.add_argument("--validation_split", type=float, default=0.2, help="We are splitting into cut and (1-cut) the dataset. We train on the cut part")

args = parser.parse_args()
DEVICE = torch.device(args.device)
print(f"▶ Loading {args.csv}")
from dataset_transformation import parse_dataset
from constants import *  # NUMERIC_COLS, CATEGORICAL_COLS, TARGET_COL

raw_df = pd.read_csv(args.csv)
X_train, y_train, X_val, y_val, X_future, y_future, num_scaler, target_scaler, ohe, ohe_cols, feature_cols, train_df, val_df, future_test_df = (
    parse_dataset(raw_df, args)
)


def _load_bundle(path: Union[str, Path]):
    b = torch.load(path, map_location=DEVICE)
    from models.power_mlp import PowerMLP
    mdl = PowerMLP(
        in_feats=len(b["feature_cols"]),
        hidden=b["hidden"],
        dropout=b["dropout"],
        use_batchnorm=b["use_batchnorm"],
    ).to(DEVICE)
    mdl.load_state_dict(b["model_state_dict"])
    mdl.eval()
    return b, mdl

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
    print("WTF IS THIS")
    y_true = _ensure_numpy_1d(y_future)
    # Convert normalized y_true to actual measurements
    y_true = y_true * bundle["target_scale"] + bundle["target_mean"]
    print(y_true)
    y_pred = predict_batch_streaming(X_future, bundle, mdl, batch_size=batch_size)
    print(y_pred)
    err = y_pred - y_true
    abs_err = np.abs(err)

    # overall metrics
    metrics = regression_metrics(y_true, y_pred)
    print("\n=== Overall metrics (future set) ===")
    for k, v in metrics.items():
        print(f"{k:>10}: {v:,.3f}")

    # low/mid/high by fixed 0–2k bins
    bins = label_bins_by_true_power(y_true)
    df = pd.DataFrame({
        "bin": bins,
        "y_true": y_true,
        "y_pred": y_pred,
        "error": err,
        "abs_error": abs_err,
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
    # 1) Pred vs True scatter
    plt.figure()
    plt.scatter(y_true, y_pred, s=6, alpha=0.6)
    lo = float(min(np.min(y_true), np.min(y_pred)))
    hi = float(max(np.max(y_true), np.max(y_pred)))
    plt.plot([lo, hi], [lo, hi])
    plt.xlabel("True Power (W)")
    plt.ylabel("Predicted Power (W)")
    plt.title("Predicted vs True (Future Set)")
    plt.tight_layout()
    plt.show()

    # 2) Signed error histogram
    plt.figure()
    plt.hist(err, bins=50)
    plt.xlabel("Signed Error (W)")
    plt.ylabel("Count")
    plt.title("Error Distribution (Pred - True)")
    plt.tight_layout()
    plt.show()

    # 3) Absolute error histogram
    plt.figure()
    plt.hist(abs_err, bins=50)
    plt.xlabel("Absolute Error (W)")
    plt.ylabel("Count")
    plt.title("Absolute Error Distribution")
    plt.tight_layout()
    plt.show()

    # 4) MAE by bin (bar)
    plt.figure()
    plt.bar(BIN_LABELS, mae_by_bin.values)
    plt.xlabel("Workload power bin (W)")
    plt.ylabel("Mean Absolute Error (W)")
    plt.title("MAE by Low/Mid/High (0–700 / 700–1400 / 1400–2000)")
    plt.tight_layout()
    plt.show()

    # 5) Boxplot of abs error per bin
    plt.figure()
    data = [df.loc[df["bin"] == b, "abs_error"].values for b in BIN_LABELS]
    plt.boxplot(data, labels=BIN_LABELS, showfliers=False)
    plt.xlabel("Workload power bin")
    plt.ylabel("Absolute Error (W)")
    plt.title("Absolute Error by Bin")
    plt.tight_layout()
    plt.show()

# ----------------- Usage -----------------
run_eval(X_future, y_future)  # works if X_future is DataFrame / np.ndarray / csr_matrix