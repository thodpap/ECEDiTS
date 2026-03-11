NUMERIC_COLS = [
# The line `    "cores_per_task",` is defining a column name "cores_per_task" in a list of numeric
# columns in a Python script. This column likely represents the number of CPU cores required per task
# in a computational task or job.
    "num_cores_req", # important 1
    "num_gpus_req", # important 2 
    "num_nodes_req", # important 3
    "mem_req", # important 4
    "num_tasks", 
    "run_time",
    "priority",
]

CATEGORICAL_COLS = [
    "user_id",  # Encode as categorical to capture per-user profiles; unknown users map to "unknown" category
    # "nodes",  # Optional: multi-hot encode allocated nodes list from the 'nodes' column
    # "hour_of_day",  # Hour when job starts (0-23) - captures time-of-day patterns (cooling, temperature)
    # "day_of_week",  # Day of week (0=Mon, 6=Sun) - captures weekday vs weekend patterns
]

TARGET_RAW = "node_power_consumption"   # raw list or scalar in CSV
TARGET_COL = "power_per_node_w"         # our cleaned & scaled target