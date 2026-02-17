# Parallel MLP Training - Configuration Guide

## Overview

All training parameters are easily configurable in `train_parallel_mlp.py`. You can modify settings without changing the core code logic.

---

## Configuration Parameters

### 1. **MODEL_CONFIG** - Model Architecture

Control the neural network structure:

```python
MODEL_CONFIG = {
    # Parallel MLPs architecture
    'parallel_hidden_dims': [64, 32],      # Hidden layer sizes for parallel MLPs
    'parallel_dropout': 0.1,                # Dropout rate (0.0-1.0) for parallel MLPs
    
    # Final MLP architecture  
    'final_hidden_dims': [64, 32],          # Hidden layer sizes for final MLP
    'final_dropout': 0.1,                   # Dropout rate (0.0-1.0) for final MLP
    
    # Activation function
    'activation': 'relu',                   # 'relu', 'elu', or 'gelu'
}
```

**Examples:**

```python
# Smaller model (faster training, less memory)
'parallel_hidden_dims': [32, 16],
'final_hidden_dims': [32, 16],

# Larger model (better accuracy, more memory)
'parallel_hidden_dims': [128, 64, 32],
'final_hidden_dims': [128, 64, 32],

# No dropout (overfitting risk, but sometimes needed)
'parallel_dropout': 0.0,
'final_dropout': 0.0,

# High dropout (underfitting risk, but helps regularization)
'parallel_dropout': 0.5,
'final_dropout': 0.5,

# Different activations
'activation': 'elu',    # Exponential Linear Unit
'activation': 'gelu',   # Gaussian Error Linear Unit (smoother than ReLU)
```

---

### 2. **TRAINING_CONFIG** - Training Parameters

Control training behavior:

```python
TRAINING_CONFIG = {
    'batch_size': 32,                       # Samples per batch (higher=more memory)
    'num_epochs': 50,                       # Max epochs (can stop early)
    'learning_rate': 0.001,                 # Adam optimizer learning rate
    'weight_decay': 0.0,                    # L2 regularization (0 = no regularization)
    'patience': 10,                         # Early stopping patience (epochs without improvement)
    'loss_function': 'mse',                 # 'mse' (Mean Squared Error) or 'mae' (Mean Absolute Error)
}
```

**Examples:**

```python
# Fast training
'batch_size': 64,
'num_epochs': 20,
'learning_rate': 0.01,

# Better accuracy (slower)
'batch_size': 16,
'num_epochs': 100,
'learning_rate': 0.0001,

# Prevent overfitting
'weight_decay': 0.001,      # L2 regularization
'patience': 5,              # Stop early if no improvement for 5 epochs

# Different loss functions
'loss_function': 'mae',     # Less sensitive to outliers
'loss_function': 'mse',     # Default, penalizes large errors more
```

---

### 3. **DATA_CONFIG** - Data Split

Control train/val/test split:

```python
DATA_CONFIG = {
    'train_fraction': 0.6,                  # 60% for training
    'val_fraction': 0.2,                    # 20% for validation
    'test_fraction': 0.2,                   # 20% for testing
}
```

**Note:** Fractions must sum to 1.0. Data is split chronologically (oldest→train, newest→test).

---

### 4. **OUTPUT_CONFIG** - Output Behavior

Control what gets saved:

```python
OUTPUT_CONFIG = {
    'save_plots': True,                     # Save training plot images
    'save_metrics': True,                   # Save metrics JSON file
    'save_model': True,                     # Save best model weights
    'output_dir': './',                     # Directory to save outputs
}
```

---

## Quick Start Examples

### Example 1: Quick Test (Fast)
```python
MODEL_CONFIG = {
    'parallel_hidden_dims': [32],
    'parallel_dropout': 0.1,
    'final_hidden_dims': [32],
    'final_dropout': 0.1,
    'activation': 'relu',
}

TRAINING_CONFIG = {
    'batch_size': 64,
    'num_epochs': 10,
    'learning_rate': 0.01,
    'weight_decay': 0.0,
    'patience': 3,
    'loss_function': 'mse',
}
```

### Example 2: Production (Best Accuracy)
```python
MODEL_CONFIG = {
    'parallel_hidden_dims': [128, 64, 32],
    'parallel_dropout': 0.2,
    'final_hidden_dims': [128, 64, 32],
    'final_dropout': 0.2,
    'activation': 'elu',
}

TRAINING_CONFIG = {
    'batch_size': 32,
    'num_epochs': 100,
    'learning_rate': 0.0005,
    'weight_decay': 0.001,
    'patience': 15,
    'loss_function': 'mse',
}
```

### Example 3: Light Model (Memory Constrained)
```python
MODEL_CONFIG = {
    'parallel_hidden_dims': [16, 8],
    'parallel_dropout': 0.05,
    'final_hidden_dims': [16, 8],
    'final_dropout': 0.05,
    'activation': 'relu',
}

TRAINING_CONFIG = {
    'batch_size': 128,
    'num_epochs': 50,
    'learning_rate': 0.001,
    'weight_decay': 0.0,
    'patience': 10,
    'loss_function': 'mse',
}
```

---

## How Parameters Affect Training

| Parameter | Effect | Higher Values |
|-----------|--------|---|
| `hidden_dims` | Model capacity | More parameters, slower, potentially better accuracy |
| `dropout` | Regularization | More regularization, prevents overfitting |
| `batch_size` | Update frequency | Fewer updates per epoch, less memory |
| `learning_rate` | Optimization speed | Faster learning, but may diverge |
| `weight_decay` | L2 regularization | Prevents large weights, underfitting risk |
| `patience` | Early stopping | Stops earlier, less training time |

---

## Output Files

When training completes with default OUTPUT_CONFIG:

- `best_mlp.pt` - Best model weights
- `training_results.json` - Metrics and hyperparameters
- `training_loss.png` - Training/validation loss curve
- `predictions_vs_actual.png` - Scatter plot of predictions

All files saved in `OUTPUT_CONFIG['output_dir']`

---

## Tips

1. **Start simple**: Begin with small `hidden_dims`, high `learning_rate`, then adjust
2. **Monitor metrics**: Check training loss to ensure learning is happening
3. **Prevent overfitting**: Increase `dropout` if val loss > train loss
4. **Prevent underfitting**: Increase model size if both losses are high
5. **Save often**: Keep `save_model: True` to preserve best weights
6. **Different activations**: Try `elu` or `gelu` if `relu` plateaus

---

**To modify**: Edit the config dictionaries at the top of `train_parallel_mlp.py` before running!
