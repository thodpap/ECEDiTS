NUMERIC_COLS = [
    "num_cores_req",
    "num_gpus_req",
    "num_nodes_req",
    "mem_req",
    "num_tasks",
    "run_time",
    "priority",
]

CATEGORICAL_COLS = [
    "user_id",
    # "priority",  # optional priority as categorical
]

TARGET_RAW = "node_power_consumption"   # raw list or scalar in CSV
TARGET_COL = "power_per_node_w"         # our cleaned & scaled target
