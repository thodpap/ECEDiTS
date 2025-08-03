NUMERIC_COLS = [
    "num_nodes_alloc",
    "cores_per_task",
    "num_cores_alloc",
    "mem_req",
    "run_time",
]
CATEGORICAL_COLS = [
    "shared",
    "priority",
    "partition",
]
TARGET_RAW = "node_power_consumption"   # raw list or scalar in CSV
target_col = "power_per_node_w"         # our cleaned & scaled target