#!/usr/bin/env python3
"""Calculate average percentage error from test_split.csv"""

import pandas as pd
import numpy as np

# Read the CSV
df = pd.read_csv('future_predictions_with_errors.csv')

# Calculate average of pct_error column
avg_pct_error = df['pct_error'].mean()

print(f"Average Percentage Error: {avg_pct_error:.2f}%")
print(f"Median Percentage Error: {df['pct_error'].median():.2f}%")
print(f"Std Dev: {df['pct_error'].std():.2f}%")
print(f"Min: {df['pct_error'].min():.2f}%")
print(f"Max: {df['pct_error'].max():.2f}%")
