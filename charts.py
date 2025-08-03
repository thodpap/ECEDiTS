import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import re

def power_consumption_chart(df, samples=5):
    # Randomly select 7 jobs from the dataset
    selected_df = df.sample(n=samples, random_state=42)

    # Plot their actual power usage over time based on the stringified list
    plt.figure(figsize=(12, 6))

    for idx, row in selected_df.iterrows():
        job_str = row["node_power_consumption"]
        job_power = np.fromstring(re.sub(r"[\[\],]", " ", job_str), sep=" ")
        # Calculate time difference in seconds and minutes
        start_time = pd.to_datetime(row["start_time"])
        end_time = pd.to_datetime(row["end_time"])
        time_diff_seconds = (end_time - start_time).total_seconds()
        time_diff_minutes = time_diff_seconds / 60
        print(f"Job {idx}: run_time={row['run_time']}, duration={time_diff_seconds:.1f}s ({time_diff_minutes:.1f}min), len(node_power_consumption)={len(job_str)}")
        plt.plot(range(len(job_power)), job_power, label=f"Job {idx}")

    plt.title("Power Consumption Over Time for 7 Random Jobs")
    plt.xlabel("Time (seconds)")
    plt.ylabel("Power (W)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()