"""
LightGBM regressor for node power consumption prediction.

Run from this folder:

    python lightgbm_prediction.py --csv ../datasets/job_table.csv --target_scaling
"""

import math, argparse, joblib
import numpy as np
import pandas as pd

try:
    from lightgbm import LGBMRegressor
except ImportError as exc:
    raise ImportError(
        "LightGBM is not installed. Install with: pip install lightgbm"
    ) from exc

from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from dataset_transformation import parse_dataset
from constants import NUMERIC_COLS, CATEGORICAL_COLS, TARGET_RAW, TARGET_COL

parser = argparse.ArgumentParser()
parser.add_argument("--csv", required=True)
parser.add_argument("--cut", type=float, default=0.8)
parser.add_argument("--validation_split", type=float, default=0.1)
parser.add_argument("--target_scaling", action="store_true")
parser.add_argument("--n_estimators", type=int, default=300)
parser.add_argument("--learning_rate", type=float, default=0.02)
parser.add_argument("--num_leaves", type=int, default=255)
parser.add_argument("--max_depth", type=int, default=12)
args = parser.parse_args()

raw_df = pd.read_csv(args.csv)
(
    X_train, y_train,
    X_val, y_val,
    X_future, y_future,
    num_scaler, target_scaler, _,
    _, feature_cols,
    train_df, val_df, future_test_df,
    known_categories,
) = parse_dataset(raw_df, args)

print(f"\nSamples  -> train: {X_train.shape[0]}  val: {X_val.shape[0]}  future: {X_future.shape[0]}")
print(f"Features -> {len(feature_cols)}")

future_test_df.to_csv("test_split.csv", index=False)
print("Saved -> test_split.csv")

model = LGBMRegressor(
    n_estimators=args.n_estimators,
    learning_rate=args.learning_rate,
    num_leaves=args.num_leaves,
    max_depth=args.max_depth,
    subsample=0.8,
    colsample_bytree=0.8,
    reg_alpha=0.1,
    reg_lambda=0.1,
    random_state=43,
    n_jobs=-1,
)

print("Training …")
model.fit(X_train, y_train)


def evaluate(tag, X, y_true):
    y_pred = model.predict(X)
    if target_scaler is not None:
        y_true = target_scaler.inverse_transform(y_true.reshape(-1, 1)).ravel()
        y_pred = target_scaler.inverse_transform(y_pred.reshape(-1, 1)).ravel()
    mae = mean_absolute_error(y_true, y_pred)
    rmse = math.sqrt(mean_squared_error(y_true, y_pred))
    r2 = r2_score(y_true, y_pred)
    mask = y_true != 0
    mape = (
        np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100
        if mask.any()
        else float("nan")
    )
    print(f"[{tag:8s}]  MAE={mae:,.0f} W   RMSE={rmse:,.0f} W   R2={r2:.4f}   MAPE={mape:.1f}%")
    return y_pred


evaluate("TRAIN", X_train, y_train)
evaluate("VAL", X_val, y_val)
y_pred_f = evaluate("FUTURE", X_future, y_future)

# Save predictions with errors
if target_scaler is not None:
    y_true_f = target_scaler.inverse_transform(y_future.reshape(-1, 1)).ravel()
else:
    y_true_f = y_future
err = y_pred_f - y_true_f
abs_err = np.abs(err)
pct_error = np.where(y_true_f != 0, (abs_err / y_true_f) * 100.0, np.nan)
results_df = pd.DataFrame({
    "y_true": y_true_f,
    "y_pred": y_pred_f,
    "error": err,
    "abs_error": abs_err,
    "pct_error": pct_error
})
results_df.to_csv("future_predictions_with_errors_job_table.csv", index=False)
print("Saved predictions -> future_predictions_with_errors_job_table.csv")


bundle = {
    "model": model,
    "num_scaler": num_scaler,
    "target_scaler": target_scaler,
    "feature_cols": feature_cols,
    "known_categories": known_categories,
    "known_users": known_categories.get("user_id", []),
}
joblib.dump(bundle, "lgbm_model.joblib")
print("Saved -> lgbm_model.joblib")

print("Done.")
