import pandas as pd

df = pd.read_parquet("../../../prediction/datasets/job_table.parquet")
df.to_csv("../../../prediction/datasets/job_table.csv", index=False)

