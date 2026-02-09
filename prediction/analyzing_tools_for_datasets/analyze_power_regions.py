import pandas as pd
import numpy as np
import re
import os
import sys

# Add mlp_approach to path to import constants
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'mlp_approach'))
from constants import TARGET_RAW

def _reduce_power(x):
    """Helper: convert "[1, 2, …]" strings → mean(float) or keep numeric."""
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(vals.mean())
    return np.nan if pd.isna(x) else float(x)

# Load dataset
input_csv = os.path.join(os.path.dirname(__file__), '..', 'datasets', 'job_table.csv')
df = pd.read_csv(input_csv)

# Apply power reduction
df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)

# Remove NaN values
df = df.dropna(subset=[TARGET_RAW])

# Define power regions (fine-grained)
regions = [
    (0, 500),
    (500, 650),
    (650, 800),
    (800, 1000),
    (1000, 2500),
    (2500, 5000),
    (5000, 10000),
    (10000, 15000),
    (15000, 25000),
    (25000, 35000),
    (35000, 50000),
    (50000, 75000),
    (75000, 100000),
    (100000, 200000),
    (200000, float('inf'))
]

print("\n" + "="*60)
print("POWER CONSUMPTION DISTRIBUTION BY REGIONS")
print("="*60)

for start, end in regions:
    if end == float('inf'):
        count = len(df[(df[TARGET_RAW] >= start)])
        print(f"  {start:>7} W - ∞     W : {count:>6} jobs")
    else:
        count = len(df[(df[TARGET_RAW] >= start) & (df[TARGET_RAW] < end)])
        print(f"  {start:>7} W - {end:>7} W : {count:>6} jobs")

print("="*60)
print(f"Total jobs: {len(df)}")
print(f"Min power: {df[TARGET_RAW].min():.2f} W")
print(f"Max power: {df[TARGET_RAW].max():.2f} W")
print(f"Mean power: {df[TARGET_RAW].mean():.2f} W")
print(f"Median power: {df[TARGET_RAW].median():.2f} W")
print("="*60 + "\n")
