NUMERIC_COLS = [
    "num_cores_req",  # important 1
    "num_gpus_req",   # important 2
    "num_nodes_req",  # important 3
    "mem_req",        # important 4
    "num_tasks",
    "run_time",
    "priority",
]

CATEGORICAL_COLS = [
    "user_id",
]

TARGET_RAW = "node_power_consumption"   # raw list or scalar in CSV
TARGET_COL = "power_per_node_w"         # our cleaned & scaled target
