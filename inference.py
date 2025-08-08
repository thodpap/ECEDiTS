import numpy as np
import pandas as pd
from pyparsing import Union
from constants import *
from dataset_transformation import parse_dataset
from models.power_mlp import PowerMLP
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset
import argparse
from pathlib import Path
from typing import Dict
import random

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

raw_df = pd.read_csv(args.csv)
X_train, y_train, X_val, y_val, X_future, y_future, num_scaler, target_scaler, ohe, ohe_cols, feature_cols, train_df, val_df, future_test_df = (
    parse_dataset(raw_df, args)
)

def _load_bundle(path: Union[str, Path]):
    b = torch.load(path, map_location=DEVICE)
    mdl = PowerMLP(len(b["feature_cols"]), hidden=b["hidden"],
                   dropout=b["dropout"], use_batchnorm=b["use_batchnorm"]).to(DEVICE)
    mdl.load_state_dict(b["model_state_dict"])
    mdl.eval()
    return b, mdl


def predict_power(job_dict: Dict) -> float:
    """Predict Watts/node for a *single* job description."""
    bundle, mdl = _load_bundle("mlp_power_predictor.pth")

    # numeric features ---------------------------------------------------------
    num_vec = np.array([job_dict[c] for c in NUMERIC_COLS], dtype=np.float32)
    num_vec = (num_vec - np.array(bundle["numeric_means"])) / np.array(bundle["numeric_scales"])

    # categorical one‑hot ------------------------------------------------------
    cat_vec = np.zeros(len(bundle["ohe_columns"]), dtype=np.float32)
    for col in bundle["categorical_cols"]:
        lvl = str(job_dict[col])
        key = f"{col}_{lvl}"
        if key in bundle["ohe_columns"]:
            cat_vec[bundle["ohe_columns"].index(key)] = 1.0

    feats = np.hstack([num_vec, cat_vec]).reshape(1, -1)
    x = torch.tensor(feats, dtype=torch.float32, device=DEVICE)

    with torch.no_grad():
        pred_norm = mdl(x).cpu().item()
    return float(pred_norm * bundle["target_scale"] + bundle["target_mean"])


if __name__ == "__main__":

    n_sections = 5
    section_size = len(raw_df) // n_sections

    results = []
    for i in range(n_sections):
        start = i * section_size
        end = (i + 1) * section_size if i < n_sections - 1 else len(raw_df)
        section = raw_df.iloc[start:end]
        sample = section.sample(1, random_state=42).to_dict(orient="records")[0]
        pred = predict_power(sample)
        actual = sample[TARGET_COL]
        results.append((i, pred, actual))
        print(f"Section {i+1}: pred={pred:.1f} W   actual={actual:.1f} W")

    print("\nSummary:")
    for i, pred, actual in results:
        print(f"Section {i+1}: pred={pred:.1f} W   actual={actual:.1f} W")
