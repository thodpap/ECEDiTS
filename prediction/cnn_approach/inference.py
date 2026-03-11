from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from scipy import sparse
from torch.utils.data import DataLoader, Dataset

from cnn_prototype import CNNPrototype
from constants import NUMERIC_COLS, CATEGORICAL_COLS, TARGET_RAW, TARGET_COL
from dataset_transformation import _reduce_power, _encode_categorical_columns


parser = argparse.ArgumentParser()
parser.add_argument("--csv", required=True, help="CSV to evaluate (e.g., future split)")
parser.add_argument("--bundle", default="cnn_power_predictor.pth", help="Path to saved CNN bundle")
parser.add_argument("--batch_size", type=int, default=512)
parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
args = parser.parse_args()

DEVICE = torch.device(args.device)


class VectorDataset(Dataset):
    def __init__(self, x_sparse, y_array):
        self.x_sparse = x_sparse
        self.y = y_array

    def __len__(self):
        return self.x_sparse.shape[0]

    def __getitem__(self, idx):
        x = self.x_sparse[idx].toarray().squeeze().astype(np.float32)
        x = np.expand_dims(x, axis=0)
        y = np.array([self.y[idx]], dtype=np.float32)
        return torch.from_numpy(x), torch.from_numpy(y)


def _prepare_features(df: pd.DataFrame, bundle: dict):
    required_cols = set(NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"])
    missing = required_cols.difference(df.columns)
    if missing:
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}")

    df = df.copy()
    df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)
    df.dropna(subset=NUMERIC_COLS + CATEGORICAL_COLS + [TARGET_RAW, "start_time"], inplace=True)
    df[TARGET_COL] = df[TARGET_RAW]

    num_scales = np.array(bundle["numeric_scales"], dtype=np.float32)
    num = df[NUMERIC_COLS].to_numpy(dtype=np.float32) / num_scales
    num_sparse = sparse.csr_matrix(num)

    known_categories = bundle.get("known_categories", {})
    cat_sparse, _, _ = _encode_categorical_columns(df, known_categories=known_categories, fit=False)

    x = sparse.hstack([num_sparse, cat_sparse], format="csr").astype(np.float32)
    y_true = df[TARGET_COL].to_numpy(dtype=np.float32)
    return x, y_true


def _load_model(bundle_path: str):
    bundle = torch.load(bundle_path, map_location="cpu")
    model = CNNPrototype(input_channels=1, num_outputs=1).to(DEVICE)
    model.load_state_dict(bundle["model_state_dict"])
    model.eval()
    return bundle, model


def _regression_metrics(y_true: np.ndarray, y_pred: np.ndarray):
    err = y_pred - y_true
    abs_err = np.abs(err)

    mae = float(np.mean(abs_err)) if len(abs_err) else float("nan")
    rmse = float(np.sqrt(np.mean(err ** 2))) if len(err) else float("nan")

    ss_res = float(np.sum(err ** 2)) if len(err) else float("nan")
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2)) if len(y_true) else float("nan")
    r2 = float(1.0 - ss_res / ss_tot) if ss_tot > 0 else float("nan")

    denom = np.where(y_true == 0, np.nan, y_true)
    mape = float(np.nanmean(np.abs(err / denom)) * 100.0) if len(err) else float("nan")

    return mae, rmse, r2, mape


def main():
    print(f"▶ Loading bundle: {args.bundle}")
    bundle, model = _load_model(args.bundle)

    print(f"▶ Loading csv: {args.csv}")
    raw_df = pd.read_csv(args.csv, low_memory=False)
    x, y_true = _prepare_features(raw_df, bundle)

    loader = DataLoader(VectorDataset(x, y_true), batch_size=args.batch_size, shuffle=False)

    preds_norm = []
    with torch.no_grad():
        for xb, _ in loader:
            xb = xb.to(DEVICE)
            p = model(xb).cpu().numpy().reshape(-1)
            preds_norm.append(p)

    pred_norm = np.concatenate(preds_norm) if preds_norm else np.array([], dtype=np.float32)
    y_pred = pred_norm * bundle["target_scale"] + bundle["target_mean"]

    err = y_pred - y_true
    abs_err = np.abs(err)
    pct_error = np.where(y_true != 0, (abs_err / y_true) * 100.0, np.nan)

    mae, rmse, r2, mape = _regression_metrics(y_true, y_pred)

    out_path = Path(f"future_predictions_with_errors_{Path(args.csv).stem}.csv")
    pd.DataFrame(
        {
            "y_true": y_true,
            "y_pred": y_pred,
            "error": err,
            "abs_error": abs_err,
            "pct_error": pct_error,
        }
    ).to_csv(out_path, index=False)

    print("\nMetrics:")
    print(f"  MAE  : {mae:,.2f} W")
    print(f"  RMSE : {rmse:,.2f} W")
    print(f"  R2   : {r2:.4f}")
    print(f"  MAPE : {mape:.2f} %")
    print(f"✅ Saved predictions -> {out_path}")


if __name__ == "__main__":
    main()
