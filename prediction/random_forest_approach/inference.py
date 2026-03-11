"""
Run a saved Random Forest on unseen data and report average error.

Usage:
    python inference.py --csv ../datasets/test_split.csv
"""

import math, argparse, joblib, re
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from constants import NUMERIC_COLS, CATEGORICAL_COLS, TARGET_RAW, TARGET_COL

parser = argparse.ArgumentParser()
parser.add_argument("--csv", required=True, help="CSV with unseen job traces")
parser.add_argument("--model", default="rf_model.joblib", help="Saved model bundle")
args = parser.parse_args()

# ── Load model bundle ────────────────────────────────────────────────────────

bundle = joblib.load(args.model)
rf             = bundle["model"]
num_scaler     = bundle["num_scaler"]
target_scaler  = bundle["target_scaler"]
feature_cols   = bundle["feature_cols"]
known_categories = bundle.get("known_categories")
if known_categories is None:
    known_categories = {"user_id": bundle.get("known_users", [])}

print(f"✅ Loaded model from {args.model}")
print(f"   Features: {feature_cols}")

# ── Load & prepare unseen data ───────────────────────────────────────────────

df = pd.read_csv(args.csv)

# Convert raw power list → mean (same logic as dataset_transformation)
def _reduce_power(x):
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(vals.mean())
    return np.nan if pd.isna(x) else float(x)

df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)
df[TARGET_COL] = df[TARGET_RAW]
df.dropna(subset=NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_COL], inplace=True)

print(f"   Samples after cleaning: {len(df)}")

# Scale numeric features (same scaler used during training)
num = num_scaler.transform(df[NUMERIC_COLS]).astype(np.float32)

# Encode categorical features using known categories from training
from dataset_transformation import _encode_categorical_columns
cat_sp, _, _ = _encode_categorical_columns(df, known_categories=known_categories, fit=False)

# Combine numeric + categorical in training order
X = np.hstack([num, cat_sp.toarray()]).astype(np.float32, copy=False)

# True targets in watts
y_true_w = df[TARGET_COL].to_numpy(dtype=np.float32)

# ── Predict ──────────────────────────────────────────────────────────────────

# If target scaling was used during training, predict in scaled space then invert
if target_scaler is not None:
    y_scaled = target_scaler.transform(y_true_w.reshape(-1, 1)).ravel()
    y_pred_scaled = rf.predict(X)
    y_pred_w = target_scaler.inverse_transform(y_pred_scaled.reshape(-1, 1)).ravel()
else:
    y_pred_w = rf.predict(X)

# ── Metrics ──────────────────────────────────────────────────────────────────

mae  = mean_absolute_error(y_true_w, y_pred_w)
rmse = math.sqrt(mean_squared_error(y_true_w, y_pred_w))
r2   = r2_score(y_true_w, y_pred_w)

mask = y_true_w != 0
mape = np.mean(np.abs((y_true_w[mask] - y_pred_w[mask]) / y_true_w[mask])) * 100 if mask.any() else float("nan")

print(f"\n{'─'*50}")
print(f"  Results on unseen data  ({len(df)} samples)")
print(f"{'─'*50}")
print(f"  MAE  : {mae:,.2f} W")
print(f"  RMSE : {rmse:,.2f} W")
print(f"  R²   : {r2:.4f}")
print(f"  MAPE : {mape:.2f} %")
print(f"{'─'*50}")

# ── Save per-sample predictions ──────────────────────────────────────────────

df["predicted_power_w"] = y_pred_w
df["abs_error_w"]       = np.abs(y_true_w - y_pred_w)
out_csv = "inference_results.csv"
df.to_csv(out_csv, index=False)
print(f"\n💾 Per-sample results → {out_csv}")
