# GNN Approach - Power Prediction using Graph Neural Networks

This folder contains an improved implementation of the GNN-based power prediction model with integrated enhancements from the MLP approach.

## Key Features

### 1. **Enhanced Data Splitting**
- Chronological train/val/test split preserving temporal order
- Configurable `--cut` parameter for train+val vs future test split
- Configurable `--validation_split` parameter for train vs validation within train+val set
- Test split saved to `../datasets/test_split.csv` for reproducibility

### 2. **Multiple Loss Functions**
- **mse** – Mean Squared Error (default)
- **l1** – Mean Absolute Error
- **huber** – Robust Huber loss
- **smoothl1** – Smooth L1 loss
- **logcosh** – Log-Cosh loss (smooth approximation to L1)
- **quantile** – Quantile loss for median regression
- **weighted** – Weighted combination of MSE and L1
- **mine** – Custom weighted loss based on power ranges (Strategy 2: Sqrt Inverse Frequency)

### 3. **Improved Training Loop**
- Proper early stopping with configurable patience
- Metric-aware loss reporting (RMSE for MSE, MAE for L1, etc.)
- Graph reconstruction every epoch for better training dynamics
- Cleaned logging output

### 4. **GNN Architecture**
- 2-layer residual GCN with configurable hidden dimensions
- Optional batch normalization
- Configurable dropout
- KNN-based graph construction with configurable k value
- Configurable batch node size for memory efficiency

## Usage

### Training with default settings (MSE loss, GNN model)
```bash
python gnn_power_prediction.py --csv ../datasets/job_table.csv
```

### Training with custom weighted loss (recommended for imbalanced power ranges)
```bash
python gnn_power_prediction.py \
    --csv ../datasets/job_table.csv \
    --loss mine \
    --use_batchnorm \
    --epochs 500 \
    --patience 20
```

### Training with different hyperparameters
```bash
python gnn_power_prediction.py \
    --csv ../datasets/job_table.csv \
    --hidden 256 \
    --dropout 0.2 \
    --batch_size 32 \
    --k_knn 10 \
    --batch_nodes 4096 \
    --learning_rate 5e-5 \
    --weight_decay 1e-5 \
    --loss l1
```

## Key Parameters

- `--csv` – Path to the CSV dataset (required)
- `--hidden` – Hidden feature dimension (default: 128)
- `--dropout` – Dropout probability (default: 0.3, use 0 to disable)
- `--use_batchnorm` – Add batch normalization layers (default: False)
- `--epochs` – Number of training epochs (default: 300)
- `--k_knn` – Number of nearest neighbors for graph construction (default: 5)
- `--cut` – Fraction of data for train+val split (default: 0.3)
- `--validation_split` – Fraction of train+val for validation (default: 0.2)
- `--batch_size` – Batch size for training (default: 16)
- `--batch_nodes` – Number of graph nodes per mini-graph (default: 2048)
- `--learning_rate` – Learning rate for Adam optimizer (default: 1e-4)
- `--weight_decay` – L2 regularization weight (default: 1e-4)
- `--patience` – Early stopping patience in epochs (default: 15)
- `--loss` – Loss function to use (default: mse)
- `--device` – Compute device cuda/cpu (default: auto-detect)
- `--charts` – Show power consumption charts (default: False)

## Outputs

### During Training
- Console output with epoch metrics (train/val loss per epoch)
- Early stopping notification when patience is exceeded
- Progress indicators for data loading and preprocessing

### After Training
- `best_gnn.pt` – Raw model weights (picked by best validation metric)
- `gnn_power_predictor.pth` – Complete bundle with:
  - Model state dict
  - Feature column names
  - Numeric feature scaler (mean and scale)
  - One-hot encoder column names
  - Target variable scaler
  - Model hyperparameters
  
- `../datasets/test_split.csv` – Test split data for evaluation

## Inference

Use the bundled `predict_power()` function:

```python
from gnn_power_prediction import predict_power

job_dict = {
    "num_cores_req": 32,
    "num_gpus_req": 0,
    "num_nodes_req": 4,
    "mem_req": 256,
    "num_tasks": 8,
    "run_time": 3600,
    "priority": "normal"
}

predicted_watts = predict_power(job_dict)
print(f"Predicted power: {predicted_watts:.1f} W")
```

## File Structure

```
gnn_approach/
├── gnn_power_prediction.py    # Main training script
├── constants.py               # Feature and target column definitions
├── dataset_transformation.py   # Data loading, cleaning, and splitting
├── models/
│   ├── __init__.py
│   └── power_gnn.py           # PowerGNN model definition
├── best_gnn.pt                # Best model weights (generated)
├── gnn_power_predictor.pth    # Inference bundle (generated)
└── README.md                  # This file
```

## Changes from Original Code

1. **Improved dataset_transformation.py**: Added test split export, better validation split handling
2. **Enhanced loss functions**: Added custom loss options for better handling of imbalanced power ranges
3. **Better training metrics**: Metric names and values adapt to the selected loss function
4. **Integrated early stopping**: Proper early stopping implementation with configurable patience
5. **Graph reconstruction**: Graphs rebuilt each epoch for better training dynamics
6. **Cleaner argument parsing**: Added `str_to_bool` helper for cleaner argument handling
7. **Better logging**: More informative epoch logs with loss-specific metrics

## Common Issues & Solutions

### Out of Memory (OOM)
- Reduce `--batch_size`
- Reduce `--batch_nodes` (smaller graphs)
- Reduce `--hidden` dimensions
- Use `--dropout` to regularize

### Training too slow
- Increase `--batch_size`
- Increase `--batch_nodes`
- Reduce `--k_knn` (fewer edges per graph)
- Use `--device cuda` if available

### Model not converging
- Increase `--epochs`
- Adjust `--learning_rate` (try 1e-5 or 5e-4)
- Try `--loss m
