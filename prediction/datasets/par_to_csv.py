import pandas as pd

df = pd.read_parquet("job_table.parquet")
df.to_csv("job_table.csv", index=False)

