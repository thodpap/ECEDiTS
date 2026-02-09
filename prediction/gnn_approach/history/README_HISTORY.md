# Training History & Experiment Tracking

This folder stores archived training runs, model checkpoints, and experimental results for the GNN power prediction model.

## Structure

```
history/
├── README_HISTORY.md                                    (this file)
├── run_YYYYMMDD_HHMMSS_[description]/                  (timestamped run folders)
│   ├── config.json                                      (hyperparameters used)
│   ├── training_log.txt                                 (epoch-by-epoch metrics)
│   ├── best_gnn.pt                                      (best model weights)
│   ├── gnn_power_predictor.pth                          (inference bundle)
│   ├── test_predictions.csv                             (test set predictions)
│   ├── test_metrics.json                                (final test metrics)
│   └── checkpoint_epoch_*.pt                            (intermediate checkpoints - optional)
└── index.csv                                            (running log of all experiments)
```

## Usage

### Automatic Saving (Recommended)

Run the training script with the `--save_history` flag to automatically save all artifacts with a timestamp:

```bash
python gnn_power_prediction.py \
    --csv ../datasets/job_table.csv \
    --epochs 500 \
    --hidden 256 \
    --save_history "my_experiment_name"
```

This creates a folder like: `history/run_20260208_143052_my_experiment_name/`

### Manual Archiving

To manually copy current results to history:

```bash
python archive_run.py "description_of_this_run"
```

### Reviewing Past Results

List all experimental runs:

```bash
python list_runs.py
```

View detailed metrics from a specific run:

```bash
python view_run.py run_20260208_143052_my_experiment_name
```

Compare multiple runs:

```bash
python compare_runs.py run_A run_B run_C
```

## File Descriptions

### config.json
Stores all hyperparameters and settings used for the run:
```json
{
    "csv": "../datasets/job_table.csv",
    "epochs": 500,
    "hidden": 256,
    "dropout": 0.2,
    "learning_rate": 1e-4,
    "batch_size": 16,
    "patience": 20,
    "k_knn": 5,
    "batch_nodes": 2048,
    "timestamp": "2026-02-08 14:30:52"
}
```

### training_log.txt
Epoch-by-epoch metrics during training:
```
Epoch 001   RMSE_train=  123.456    RMSE_val=  125.678
Epoch 002   RMSE_train=  122.345    RMSE_val=  124.567
...
⏹️  Early stopping triggered at epoch 156.
```

### test_metrics.json
Final test set evaluation results:
```json
{
    "rmse_w": 45.123,
    "mae_w": 32.456,
    "mape_percent": 12.34,
    "r2": 0.8934,
    "num_test_samples": 45000
}
```

### test_predictions.csv
Full test set predictions with errors (useful for detailed analysis):
```
predicted_power_w,actual_power_w,error_w,abs_error_w,percent_error
650.5,648.2,2.3,2.3,0.35
750.2,752.1,-1.9,1.9,0.25
...
```

### index.csv
Running log of all experiments:
```
run_folder,description,model_type,hidden_dim,dropout,epochs_trained,test_rmse,test_mae,test_r2,timestamp
run_20260208_143052_baseline,baseline gnn,gnn,256,0.2,156,45.123,32.456,0.8934,2026-02-08 14:30:52
run_20260208_150215_high_dropout,testing high dropout,gnn,256,0.5,89,48.234,35.123,0.8756,2026-02-08 15:02:15
...
```

## Workflow Example

1. **Experiment Phase**: Run multiple training experiments
   ```bash
   python gnn_power_prediction.py --csv ../datasets/job_table.csv --hidden 128 --save_history "exp_hidden_128"
   python gnn_power_prediction.py --csv ../datasets/job_table.csv --hidden 256 --save_history "exp_hidden_256"
   python gnn_power_prediction.py --csv ../datasets/job_table.csv --hidden 512 --save_history "exp_hidden_512"
   ```

2. **Analysis Phase**: Review and compare results
   ```bash
   python list_runs.py
   python compare_runs.py run_20260208_143052_exp_hidden_128 \
                          run_20260208_143212_exp_hidden_256 \
                          run_20260208_143332_exp_hidden_512
   ```

3. **Selection Phase**: Choose best configuration
   ```bash
   python view_run.py run_20260208_143212_exp_hidden_256
   ```

4. **Production Phase**: Deploy selected model
   ```bash
   cp -r history/run_20260208_143212_exp_hidden_256 production/
   ```

## Best Practices

1. **Use descriptive names**: `exp_batchnorm_dropout` not just `run_1`
2. **Track all hyperparameters**: The config.json automatically captures these
3. **Keep important notes**: Add experiment descriptions when saving
4. **Clean up garbage**: Move failed/test runs to `garbage/` folder periodically
5. **Version control**: Commit `index.csv` to track experiments over time

## Garbage Folder

Use the `garbage/` folder for temporary files, failed runs, or experimental code:

```
garbage/
├── failed_experiment_01/
├── test_preprocessing.py
├── old_model_weights.pt
└── ...
```

You can safely delete from here as needed.

## Integration with Version Control

Consider `.gitignore` strategy:

```gitignore
# Track history index but not large model files
history/index.csv
!history/*.csv

# Ignore model weights and predictions
history/*/best_gnn.pt
history/*/gnn_power_predictor.pth
history/*/test_predictions.csv
history/*/training_log.txt

# Ignore garbage folder entirely
garbage/
```

This keeps experiment metadata tracked while avoiding large binary files.
