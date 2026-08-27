import os
import pandas as pd
import numpy as np
import re

CSV_PATH = "/home/nikosthedev/Desktop/ECEDiTS/prediction/datasets/job_table.csv"

def _reduce_power(x):
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(vals.mean())
    return np.nan if pd.isna(x) else float(x)

# Read only the first 500 rows to find paradoxes
print(f"Loading first 500 rows from {CSV_PATH}...")
df = pd.read_csv(CSV_PATH, nrows=500)

df["node_power_consumption"] = df["node_power_consumption"].apply(_reduce_power)
df.dropna(subset=["num_cores_req", "num_gpus_req", "mem_req", "node_power_consumption"], inplace=True)

pairs = []

# Paradox 1: Same specs, very different power
same_specs = df[df.duplicated(subset=["num_cores_req", "num_gpus_req", "mem_req"], keep=False)]
grouped = same_specs.groupby(["num_cores_req", "num_gpus_req", "mem_req"])
for name, group in grouped:
    if len(group) >= 2:
        min_p = group["node_power_consumption"].min()
        max_p = group["node_power_consumption"].max()
        if max_p - min_p > 100:
            min_row = group[group["node_power_consumption"] == min_p].iloc[0]
            max_row = group[group["node_power_consumption"] == max_p].iloc[0]
            pairs.append({
                "description": f"Ίδιες Απαιτήσεις (CPU:{min_row.num_cores_req}, GPU:{min_row.num_gpus_req}), διαφορετική κατανάλωση.",
                "job1": f"ID: {min_row.name}, Ισχύς: {min_row.node_power_consumption:.1f}W",
                "job2": f"ID: {max_row.name}, Ισχύς: {max_row.node_power_consumption:.1f}W"
            })
            if len(pairs) >= 2:
                break

# Paradox 2: Less hardware, more power
df = df.sort_values(by="node_power_consumption")
if len(pairs) < 4:
    # Find a job with small hardware but huge power, vs huge hardware small power
    small_hw = df[(df["num_cores_req"] <= 16) & (df["num_gpus_req"] == 0) & (df["node_power_consumption"] > 300)]
    large_hw = df[(df["num_cores_req"] > 32) & (df["num_gpus_req"] > 0) & (df["node_power_consumption"] < 200)]
    
    if not small_hw.empty and not large_hw.empty:
        s_row = small_hw.iloc[-1]
        l_row = large_hw.iloc[0]
        pairs.append({
            "description": f"Περισσότερο Υλικό αλλά λιγότερη ισχύς.",
            "job1": f"Μικρό Υλικό: ID {s_row.name}, CPU:{s_row.num_cores_req}, GPU:{s_row.num_gpus_req}, Ισχύς: {s_row.node_power_consumption:.1f}W",
            "job2": f"Μεγάλο Υλικό: ID {l_row.name}, CPU:{l_row.num_cores_req}, GPU:{l_row.num_gpus_req}, Ισχύς: {l_row.node_power_consumption:.1f}W"
        })

# Fallback: Just get any pairs with large discrepancies if we don't have 4
if len(pairs) < 4:
    for i in range(4 - len(pairs)):
        if len(df) > i * 2 + 1:
            row1 = df.iloc[i]
            row2 = df.iloc[- (i + 1)]
            pairs.append({
                "description": f"Σύγκριση τυχαίων άκρων (Χαμηλή vs Υψηλή)",
                "job1": f"ID {row1.name}: CPU:{row1.num_cores_req}, GPU:{row1.num_gpus_req}, Ισχύς: {row1.node_power_consumption:.1f}W",
                "job2": f"ID {row2.name}: CPU:{row2.num_cores_req}, GPU:{row2.num_gpus_req}, Ισχύς: {row2.node_power_consumption:.1f}W"
            })

for i, p in enumerate(pairs[:4], 1):
    print(f"[{i}] {p['description']}")
    print(f"    - {p['job1']}")
    print(f"    - {p['job2']}")
    print()
