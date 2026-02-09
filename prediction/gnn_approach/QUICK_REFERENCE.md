# GNN Approach - History & Experiment Tracking Quick Reference

## Quick Start

### Archive Current Run
```bash
python archive_run.py "description of this experiment"
```

Creates: `history/run_YYYYMMDD_HHMMSS_description/`

### View All Runs
```bash
python list_runs.py
```

### View Single Run Details
```bash
python view_run.py run_20260208_143052_exp_hidden_256
```

### Compare Multiple Runs
```bash
python compare_runs.py run_exp_1 run_exp_2 run_exp_3
```

Compare all runs from a specific date:
```bash
python compare_runs.py "run_20260208_*"
```

## Folder Structure

```
gnn_approach/
├── gnn_power_prediction.py         Main training script
├── constants.py
├── dataset_transformation.py
├── models/
│
├── history/                        Archive of past runs
│   ├── README_HISTORY.md          Full documentation
│   ├── run_20260208_143052_baseline/
│   │   ├── metadata.json
│   │   ├── best_gnn.pt
│   │   ├── gnn_power_predictor.pth
│   │   └── test_predictions.csv
│   └── run_20260208_143212_high_dropout/
│       └── ...
│
├── garbage/                        Temporary/failed files
│   └── README.md
│
└── [Utility scripts]
    ├── archive_run.py              Archive current run to history
    ├── list_runs.py                List all archived runs
    ├── view_run.py                 View details of one run
    └── compare_runs.py             Compare multiple runs
```

## Typical Workflow

### 1. Experiment Phase: Try Different Configurations

```bash
# Baseline
python gnn_power_prediction.py --csv ../datasets/job_table.csv --epochs 100
python archive_run.py "baseline gnn"

# With batch norm
python gnn_power_prediction.py --csv ../datasets/job_table.csv --use_batchnorm --epochs 100
python archive_run.py "with batch normalization"

# Higher dropout
python gnn_power_prediction.py --csv ../datasets/job_table.csv --dropout 0.5 --epochs 100
python archive_run.py "high dropout 0.5"
```

### 2. Analysis Phase: Review Results

```bash
# See all runs
python list_runs.py

# Compare them
python compare_runs.py "run_20260208_*"

# View details of best one
python view_run.py run_20260208_143212_with_batch_normalization
```

### 3. Selection Phase: Choose Winner

Based on comparison results, identify the best configuration.

### 4. Production Phase: Deploy

```bash
# Copy best run to production
cp -r history/run_20260208_143212_with_batch_normalization/ /path/to/production/
```

## File Descriptions

### metadata.json
```json
{
    "description": "with batch normalization",
    "timestamp": "2026-02-08T14:32:12.123456",
    "artifacts_copied": 3,
    "source_directory": "/home/user/ECEDiTS/prediction/gnn_approach"
}
```

### test_metrics.json (if available)
```json
{
    "rmse_w": 45.123,
    "mae_w": 32.456,
    "mape_percent": 12.34,
    "r2": 0.8934,
    "num_test_samples": 45000
}
```

## Common Tasks

### Create Experiment Series
```bash
for hidden in 64 128 256 512; do
    echo "Testing hidden dimension: $hidden"
    python gnn_power_prediction.py --csv ../datasets/job_table.csv --hidden $hidden --epochs 100
    python archive_run.py "hidden_dim_${hidden}"
done

# Then compare all
python compare_runs.py "run_*hidden_dim*"
```

### Clean Up Old Garbage
```bash
# Check what's in garbage
ls -lh garbage/

# Move old stuff to archive
mkdir -p garbage/2026-01
mv garbage/failed_* garbage/2026-01/
```

### Generate Comparison Report
```bash
python compare_runs.py "run_*" > comparison_report.txt
cat comparison_report.txt
```

## Tips & Best Practices

1. **Use descriptive names**
   ```bash
   python archive_run.py "exp_hidden_256_dropout_0.3"  # Good
   python archive_run.py "run_1"                        # Bad
   ```

2. **Archive after every significant experiment**
   ```bash
   python archive_run.py "after tuning learning rate"
   ```

3. **Compare systematically**
   ```bash
   # Group experiments logically
   python compare_runs.py "run_*hidden*"   # All hidden dim experiments
   python compare_runs.py "run_*dropout*"  # All dropout experiments
   ```

4. **Keep notes**: Add description so you remember what you were testing

5. **Use wildcards for batch operations**
   ```bash
   python compare_runs.py "run_20260208_*"  # All from today
   ```

## Troubleshooting

### "Run folder not found"
```bash
# Check available runs
python list_runs.py

# Use exact name from the list
python view_run.py run_20260208_143052_experiment
```

### Missing metrics/artifacts
When you archive, some files might not exist yet. That's okay - they're optional.
The important .json files will be created if using the main training script.

### Comparing very similar metrics
Use multiple decimal places to see differences:
```bash
# Shown in compare_runs output automatically
# RMSE: 45.123 vs 45.124
```

## Advanced: Automated Archiving

To automatically archive after each run, modify your training script:

```bash
python gnn_power_prediction.py --csv ../datasets/job_table.csv --epochs 100 && \
python archive_run.py "auto archived run"
```

Or create a bash script:
```bash
#!/bin/bash
DESC="$1"
python gnn_power_prediction.py --csv ../datasets/job_table.csv "$@"
if [ $? -eq 0 ]; then
    python archive_run.py "$DESC"
fi
```

## See Also

- [README_HISTORY.md](history/README_HISTORY.md) - Full history documentation
- [garbage/README.md](garbage/README.md) - Garbage folder guide
