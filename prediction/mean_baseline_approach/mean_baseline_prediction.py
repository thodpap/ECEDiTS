from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd


SCRIPT_DIR = Path(__file__).resolve().parent
MLP_APPROACH_DIR = SCRIPT_DIR.parent / "mlp_approach"

if str(MLP_APPROACH_DIR) not in sys.path:
    sys.path.insert(0, str(MLP_APPROACH_DIR))

from dataset_transformation import parse_dataset  # noqa: E402


def regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    err = y_pred - y_true
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    ss_res = float(np.sum(err ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else float("nan")
    denom = np.where(y_true == 0, np.nan, y_true)
    mape = float(np.nanmean(np.abs(err / denom)) * 100.0)
    med_ae = float(np.median(np.abs(err)))
    return {
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2,
        "MAPE_%": mape,
        "Median_AE": med_ae,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Evaluate a mean-value regression baseline on the future test split."
    )
    parser.add_argument("--csv", required=True, help="CSV with job traces")
    parser.add_argument(
        "--cut",
        type=float,
        default=0.8,
        help="Fraction of oldest jobs used for train+val; newest jobs form the future test split",
    )
    parser.add_argument(
        "--validation_split",
        type=float,
        default=0.1,
        help="Validation split within the train+val window",
    )
    parser.add_argument(
        "--output_json",
        action="store_true",
        help="Also write metrics as JSON next to the predictions CSV",
    )
    args = parser.parse_args()

    args.target_scaling = False

    csv_path = Path(args.csv)
    dataset_name = csv_path.stem

    print(f"▶ Loading {csv_path}")
    raw_df = pd.read_csv(csv_path)
    (
        _X_train,
        y_train,
        _X_val,
        y_val,
        _X_future,
        y_future,
        _num_scaler,
        _target_scaler,
        _ohe,
        _ohe_cols,
        _feature_cols,
        train_df,
        val_df,
        future_test_df,
        _known_categories,
    ) = parse_dataset(raw_df, args)

    test_split_path = SCRIPT_DIR.parent / "datasets" / "test_split.csv"
    future_test_df.to_csv(test_split_path, index=False)
    print(f"✅ Saved test split to {test_split_path}")

    mean_prediction = float(np.mean(y_train))
    median_prediction = float(np.median(y_train))
    print(f"∅ Training-target mean baseline:   {mean_prediction:,.3f} W")
    print(f"∅ Training-target median baseline: {median_prediction:,.3f} W")
    print(f"∅ Split sizes: train={len(train_df)} val={len(val_df)} future={len(future_test_df)}")

    y_val_pred = np.full(shape=y_val.shape, fill_value=mean_prediction, dtype=np.float32)
    y_future_pred = np.full(shape=y_future.shape, fill_value=mean_prediction, dtype=np.float32)

    val_metrics = regression_metrics(y_val, y_val_pred)
    future_metrics = regression_metrics(y_future, y_future_pred)

    future_err = y_future_pred - y_future
    future_abs_err = np.abs(future_err)
    future_pct_error = np.where(
        y_future != 0,
        (future_abs_err / y_future) * 100.0,
        np.nan,
    )

    results_df = pd.DataFrame(
        {
            "y_true": y_future,
            "y_pred": y_future_pred,
            "error": future_err,
            "abs_error": future_abs_err,
            "pct_error": future_pct_error,
            "baseline": "train_mean",
        }
    )

    predictions_path = SCRIPT_DIR / f"future_predictions_with_errors_{dataset_name}.csv"
    results_df.to_csv(predictions_path, index=False)
    print(f"✅ Saved predictions with errors → {predictions_path}")

    print("\n=== Mean Baseline Metrics (Validation Set) ===")
    for key, value in val_metrics.items():
        print(f"{key:>12}: {value:,.3f}")

    print("\n=== Mean Baseline Metrics (Future Test Set) ===")
    for key, value in future_metrics.items():
        print(f"{key:>12}: {value:,.3f}")

    avg_pct_error = float(results_df["pct_error"].mean())
    median_pct_error = float(results_df["pct_error"].median())
    std_pct_error = float(results_df["pct_error"].std())
    min_pct_error = float(results_df["pct_error"].min())
    max_pct_error = float(results_df["pct_error"].max())

    print("\n=== Percentage Error Statistics (Future Test Set) ===")
    print(f"Average Percentage Error: {avg_pct_error:.2f}%")
    print(f"Median Percentage Error:  {median_pct_error:.2f}%")
    print(f"Std Dev:                  {std_pct_error:.2f}%")
    print(f"Min:                      {min_pct_error:.2f}%")
    print(f"Max:                      {max_pct_error:.2f}%")

    if args.output_json:
        metrics_payload = {
            "baseline": "train_mean",
            "dataset_csv": str(csv_path),
            "dataset_name": dataset_name,
            "train_mean_prediction": mean_prediction,
            "train_median_prediction": median_prediction,
            "n_train": len(train_df),
            "n_val": len(val_df),
            "n_future": len(future_test_df),
            "validation_metrics": val_metrics,
            "future_metrics": future_metrics,
            "future_percentage_error_stats": {
                "avg_pct_error": avg_pct_error,
                "median_pct_error": median_pct_error,
                "std_pct_error": std_pct_error,
                "min_pct_error": min_pct_error,
                "max_pct_error": max_pct_error,
            },
        }
        json_path = SCRIPT_DIR / f"metrics_{dataset_name}.json"
        json_path.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")
        print(f"✅ Saved metrics JSON → {json_path}")

    print("\n✅ Mean baseline evaluation complete!")


if __name__ == "__main__":
    main()