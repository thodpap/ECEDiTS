NUMERIC_COLS = [
# The line `    "cores_per_task",` is defining a column name "cores_per_task" in a list of numeric
# columns in a Python script. This column likely represents the number of CPU cores required per task
# in a computational task or job.
    "num_cores_req",
    "num_gpus_req",
    "num_nodes_req",
    "mem_req",
    "num_tasks",
    "run_time",
]

CATEGORICAL_COLS = [
    # "shared",
    "priority",
    # "partition", These were removed as it is dangerous to have irrelevant columns in trainning
]
TARGET_RAW = "node_power_consumption"   # raw list or scalar in CSV
TARGET_COL = "power_per_node_w"         # our cleaned & scaled target