"""
Training script for Parallel MLP architecture (4 MLPs).

Architecture:
- 4 Parallel MLPs (mem, cores, gpus, nodes)
  Each takes 3 inputs: (requested_resource, num_tasks, run_time) → predicts allocated resource
- Final MLP takes: [mlp_mem_out, mlp_cores_out, mlp_gpus_out, mlp_nodes_out, num_tasks, run_time, priority]
  → predicts power consumption
- Evaluates with MAE, RMSE, MAPE metrics in Watts
"""

import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import DataLoader, TensorDataset
import numpy as np
import pandas as pd
from pathlib import Path
import json
from tqdm import tqdm
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation

from data_preprocessing_parallel_cnn import ParallelMLPDataPreprocessor


# =====================================================================
# ⚙️  CONFIGURATION - EASY TO MODIFY
# =====================================================================

# Model Architecture Configuration
MODEL_CONFIG = {
    # Parallel MLPs hidden dimensions
    'parallel_hidden_dims': [2048, 1024, 512, 256, 128],      # [hidden_layer_1, hidden_layer_2, ...]
    'parallel_dropout': 0.01,                # Dropout rate for parallel MLPs
    
    # Final MLP hidden dimensions
    'final_hidden_dims': [1024, 512, 256, 128, 64, 32],          # [hidden_layer_1, hidden_layer_2, ...]
    'final_dropout': 0.1,                   # Dropout rate for final MLP
    
    # Activation function (use 'relu', 'elu', 'gelu')
    'activation': 'relu',
}

# Training Configuration
TRAINING_CONFIG = {
    'batch_size': 128,                       # Batch size for DataLoader
    'num_epochs': 300,                       # Maximum number of epochs
    'learning_rate': 0.0001,                 # Adam learning rate
    'weight_decay': 0,                    # L2 regularization (0 = no regularization)
    'patience': 5,                         # Early stopping patience (epochs without improvement)
    'loss_function': 'mse',                 # 'mse' or 'mae'
}

# Data Configuration
DATA_CONFIG = {
    'train_fraction': 0.85,                  # Fraction for training
    'val_fraction': 0.14,                    # Fraction for validation
    'test_fraction': 0.01,                   # Fraction for testing
}

# Output Configuration
OUTPUT_CONFIG = {
    'save_plots': False,                    # Live plot display instead
    'save_metrics': False,                  # Print metrics instead of saving
    'save_model': True,                     # Save best model
    'output_dir': './',                     # Output directory
}

# =====================================================================


class ParallelMLPNet(nn.Module):
    """
    Parallel MLP Architecture (4 MLPs):
    - 4 Parallel MLPs: each takes (all 4 resources + num_tasks) -> predicts allocated resource
    - Final MLP: concatenates 4 MLP outputs with [num_tasks, run_time, priority]
    """
    
    def __init__(self, model_config=None):
        super(ParallelMLPNet, self).__init__()
        
        if model_config is None:
            model_config = MODEL_CONFIG
        
        parallel_hidden = model_config['parallel_hidden_dims']
        parallel_dropout = model_config['parallel_dropout']
        final_hidden = model_config['final_hidden_dims']
        final_dropout = model_config['final_dropout']
        activation = model_config['activation'].lower()
        
        # Select activation function
        if activation == 'relu':
            self.act_fn = nn.ReLU()
        elif activation == 'elu':
            self.act_fn = nn.ELU()
        elif activation == 'gelu':
            self.act_fn = nn.GELU()
        else:
            self.act_fn = nn.ReLU()
        
        # Helper function to build MLP layers
        def build_mlp(input_dim, output_dim, hidden_dims, dropout_rate):
            layers = []
            in_dim = input_dim
            
            # Hidden layers
            for h_dim in hidden_dims:
                layers.append(nn.Linear(in_dim, h_dim))
                layers.append(self.act_fn)
                if dropout_rate > 0:
                    layers.append(nn.Dropout(dropout_rate))
                in_dim = h_dim
            
            # Output layer (no activation or dropout on output)
            layers.append(nn.Linear(in_dim, output_dim))
            return nn.Sequential(*layers)
        
        # ===== Parallel MLPs (Input: 3, Output: 1) =====
        self.mlp_mem = build_mlp(3, 1, parallel_hidden, parallel_dropout)
        self.mlp_cores = build_mlp(3, 1, parallel_hidden, parallel_dropout)
        self.mlp_gpus = build_mlp(3, 1, parallel_hidden, parallel_dropout)
        self.mlp_nodes = build_mlp(3, 1, parallel_hidden, parallel_dropout)
        
        # ===== Final MLP (Input: 7, Output: 1) =====
        self.final_mlp = build_mlp(7, 1, final_hidden, final_dropout)
    
    def forward(self, mem_in, cores_in, gpus_in, nodes_in, auxiliary_in):
        """
        Forward pass.
        
        Args:
            mem_in: (batch_size, 3) - [mem_req, num_tasks, run_time]
            cores_in: (batch_size, 3) - [num_cores_req, num_tasks, run_time]
            gpus_in: (batch_size, 3) - [num_gpus_req, num_tasks, run_time]
            nodes_in: (batch_size, 3) - [num_nodes_req, num_tasks, run_time]
            auxiliary_in: (batch_size, 3) - [num_tasks, run_time, priority]
        
        Returns:
            power_pred: (batch_size,) - predicted power
        """
        # Process through parallel MLPs
        mem_out = self.mlp_mem(mem_in).squeeze(-1)           # (batch_size,)
        cores_out = self.mlp_cores(cores_in).squeeze(-1)     # (batch_size,)
        gpus_out = self.mlp_gpus(gpus_in).squeeze(-1)        # (batch_size,)
        nodes_out = self.mlp_nodes(nodes_in).squeeze(-1)     # (batch_size,)
        
        # Concatenate all 4 MLP outputs with auxiliary inputs
        # [mem_out, cores_out, gpus_out, nodes_out] + [num_tasks, run_time, priority]
        final_input = torch.cat([
            mem_out.unsqueeze(1),      # (batch_size, 1)
            cores_out.unsqueeze(1),    # (batch_size, 1)
            gpus_out.unsqueeze(1),     # (batch_size, 1)
            nodes_out.unsqueeze(1),    # (batch_size, 1)
            auxiliary_in               # (batch_size, 3)
        ], dim=1)  # (batch_size, 7)
        
        # Final MLP predicts power
        power_pred = self.final_mlp(final_input).squeeze(-1)  # (batch_size,)
        return power_pred


def train_epoch(model, train_loader, criterion, optimizer, device):
    """Train for one epoch."""
    model.train()
    total_loss = 0.0
    
    for mem_in, cores_in, gpus_in, nodes_in, auxiliary_in, targets in train_loader:
        mem_in = mem_in.to(device)
        cores_in = cores_in.to(device)
        gpus_in = gpus_in.to(device)
        nodes_in = nodes_in.to(device)
        auxiliary_in = auxiliary_in.to(device)
        targets = targets.to(device)
        
        optimizer.zero_grad()
        predictions = model(mem_in, cores_in, gpus_in, nodes_in, auxiliary_in)
        loss = criterion(predictions, targets)
        loss.backward()
        optimizer.step()
        
        total_loss += loss.item() * len(targets)
    
    return total_loss / len(train_loader.dataset)


def evaluate(model, val_loader, criterion, device):
    """Evaluate on validation set."""
    model.eval()
    total_loss = 0.0
    all_predictions = []
    all_targets = []
    
    with torch.no_grad():
        for mem_in, cores_in, gpus_in, nodes_in, auxiliary_in, targets in val_loader:
            mem_in = mem_in.to(device)
            cores_in = cores_in.to(device)
            gpus_in = gpus_in.to(device)
            nodes_in = nodes_in.to(device)
            auxiliary_in = auxiliary_in.to(device)
            targets = targets.to(device)
            
            predictions = model(mem_in, cores_in, gpus_in, nodes_in, auxiliary_in)
            loss = criterion(predictions, targets)
            total_loss += loss.item() * len(targets)
            
            all_predictions.append(predictions.cpu().numpy())
            all_targets.append(targets.cpu().numpy())
    
    all_predictions = np.concatenate(all_predictions, axis=0).ravel()
    all_targets = np.concatenate(all_targets, axis=0).ravel()
    
    return {
        'loss': total_loss / len(val_loader.dataset),
        'predictions': all_predictions,
        'targets': all_targets
    }


def compute_metrics(predictions, targets, scaler_target):
    """
    Compute MAE, RMSE, MAPE in Watts (denormalized).
    
    Args:
        predictions: (n,) normalized predictions
        targets: (n,) normalized targets
        scaler_target: fitted StandardScaler for denormalization
    
    Returns:
        dict with MAE, RMSE, MAPE (all in Watts)
    """
    # Denormalize to Watts
    pred_watts = scaler_target.inverse_transform(predictions.reshape(-1, 1)).ravel()
    target_watts = scaler_target.inverse_transform(targets.reshape(-1, 1)).ravel()
    
    # Compute errors
    errors = np.abs(pred_watts - target_watts)
    
    mae = np.mean(errors)
    rmse = np.sqrt(np.mean((pred_watts - target_watts) ** 2))
    
    # MAPE with small epsilon to avoid division by zero
    epsilon = 1e-8
    mape = np.mean(np.abs((target_watts - pred_watts) / (np.abs(target_watts) + epsilon))) * 100
    
    return {
        'mae_watts': mae,
        'rmse_watts': rmse,
        'mape_percent': mape,
    }


def plot_results(train_losses, val_losses, test_pred, test_targets, scaler_target, output_dir='./'):
    """Display live training curves and predictions vs targets."""
    
    # Create figure with 2 subplots
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5))
    
    # Plot training curves
    ax1.plot(train_losses, label='Train Loss', marker='o', linewidth=2, markersize=6)
    ax1.plot(val_losses, label='Val Loss', marker='s', linewidth=2, markersize=6)
    ax1.set_xlabel('Epoch', fontsize=12)
    ax1.set_ylabel('Loss (MSE)', fontsize=12)
    ax1.set_title('Training and Validation Loss', fontsize=14, fontweight='bold')
    ax1.legend(fontsize=11)
    ax1.grid(True, alpha=0.3)
    
    # Plot predictions vs targets
    test_pred_watts = scaler_target.inverse_transform(test_pred.reshape(-1, 1)).ravel()
    test_targets_watts = scaler_target.inverse_transform(test_targets.reshape(-1, 1)).ravel()
    
    ax2.scatter(test_targets_watts, test_pred_watts, alpha=0.3, s=10)
    # Add diagonal line
    min_val = min(test_targets_watts.min(), test_pred_watts.min())
    max_val = max(test_targets_watts.max(), test_pred_watts.max())
    ax2.plot([min_val, max_val], [min_val, max_val], 'r--', lw=2, label='Perfect Prediction')
    ax2.set_xlabel('Actual Power (W)', fontsize=12)
    ax2.set_ylabel('Predicted Power (W)', fontsize=12)
    ax2.set_title('Predicted vs Actual Power Consumption', fontsize=14, fontweight='bold')
    ax2.legend(fontsize=11)
    ax2.grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.show()


def main():
    """Main training pipeline."""
    print("\n" + "="*70)
    print("PARALLEL MLP TRAINING (4 MLPs)")
    print("="*70)
    print("\n⚙️  Configuration:")
    print(f"   Model: {MODEL_CONFIG}")
    print(f"   Training: {TRAINING_CONFIG}")
    print(f"   Data: {DATA_CONFIG}")
    
    # Device
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"\nDevice: {device}")
    
    # Extract hyperparameters from config
    batch_size = TRAINING_CONFIG['batch_size']
    num_epochs = TRAINING_CONFIG['num_epochs']
    learning_rate = TRAINING_CONFIG['learning_rate']
    patience = TRAINING_CONFIG['patience']
    weight_decay = TRAINING_CONFIG['weight_decay']
    loss_fn_type = TRAINING_CONFIG['loss_function']
    
    # ===== Preprocessing =====
    print(f"\n📊 Loading and preprocessing data...")
    preprocessor = ParallelMLPDataPreprocessor()
    
    data = preprocessor.preprocess(
        train_fraction=DATA_CONFIG['train_fraction'],
        val_fraction=DATA_CONFIG['val_fraction'],
        test_fraction=DATA_CONFIG['test_fraction'],
    )
    
    # Extract datasets
    train_data = data['train']
    val_data = data['val']
    test_data = data['test']
    
    print(f"\n✓ Train set: {data['metadata']['n_samples']['train']} samples")
    print(f"✓ Val set: {data['metadata']['n_samples']['val']} samples")
    print(f"✓ Test set: {data['metadata']['n_samples']['test']} samples")
    
    # Prepare DataLoaders
    # Each parallel MLP input is (n, 2), auxiliary is (n, 3)
    train_loader = DataLoader(
        TensorDataset(
            torch.from_numpy(train_data['parallel_inputs']['mlp_mem']),
            torch.from_numpy(train_data['parallel_inputs']['mlp_cores']),
            torch.from_numpy(train_data['parallel_inputs']['mlp_gpus']),
            torch.from_numpy(train_data['parallel_inputs']['mlp_nodes']),
            torch.from_numpy(train_data['auxiliary_inputs']),
            torch.from_numpy(train_data['final_targets']),
        ),
        batch_size=batch_size,
        shuffle=True,
    )
    
    val_loader = DataLoader(
        TensorDataset(
            torch.from_numpy(val_data['parallel_inputs']['mlp_mem']),
            torch.from_numpy(val_data['parallel_inputs']['mlp_cores']),
            torch.from_numpy(val_data['parallel_inputs']['mlp_gpus']),
            torch.from_numpy(val_data['parallel_inputs']['mlp_nodes']),
            torch.from_numpy(val_data['auxiliary_inputs']),
            torch.from_numpy(val_data['final_targets']),
        ),
        batch_size=batch_size,
        shuffle=False,
    )
    
    test_loader = DataLoader(
        TensorDataset(
            torch.from_numpy(test_data['parallel_inputs']['mlp_mem']),
            torch.from_numpy(test_data['parallel_inputs']['mlp_cores']),
            torch.from_numpy(test_data['parallel_inputs']['mlp_gpus']),
            torch.from_numpy(test_data['parallel_inputs']['mlp_nodes']),
            torch.from_numpy(test_data['auxiliary_inputs']),
            torch.from_numpy(test_data['final_targets']),
        ),
        batch_size=batch_size,
        shuffle=False,
    )
    
    # ===== Build Model =====
    print(f"\n🏗️  Building model...")
    model = ParallelMLPNet(model_config=MODEL_CONFIG).to(device)
    
    # Count parameters
    total_params = sum(p.numel() for p in model.parameters())
    
    parallel_dims = ' → '.join(map(str, [3] + MODEL_CONFIG['parallel_hidden_dims'] + [1]))
    final_dims = ' → '.join(map(str, [7] + MODEL_CONFIG['final_hidden_dims'] + [1]))
    
    print(f"Model architecture:")
    print(f"  - 4 Parallel MLPs: {parallel_dims} (dropout={MODEL_CONFIG['parallel_dropout']})")
    print(f"  - Final MLP: {final_dims} (dropout={MODEL_CONFIG['final_dropout']})")
    print(f"  - Activation: {MODEL_CONFIG['activation'].upper()}")
    print(f"Total parameters: {total_params:,}")
    
    # ===== Training Setup =====
    # Select loss function
    if loss_fn_type.lower() == 'mse':
        criterion = nn.MSELoss()
    elif loss_fn_type.lower() == 'mae':
        criterion = nn.L1Loss()
    else:
        criterion = nn.MSELoss()
    
    optimizer = optim.Adam(model.parameters(), lr=learning_rate, weight_decay=weight_decay)
    
    print(f"\n🚀 Training for {num_epochs} epochs...")
    print(f"   Loss function: {loss_fn_type.upper()}")
    print(f"   Learning rate: {learning_rate}")
    print(f"   Weight decay (L2): {weight_decay}")
    print(f"   Batch size: {batch_size}")
    
    train_losses = []
    val_losses = []
    best_val_loss = float('inf')
    patience_counter = 0
    
    # Setup live plotting - single plot
    plt.ion()  # Interactive mode on
    fig, ax = plt.subplots(figsize=(12, 6))
    line_train, = ax.plot([], [], label='Train Loss', marker='o', linewidth=2, markersize=6)
    line_val, = ax.plot([], [], label='Val Loss', marker='s', linewidth=2, markersize=6)
    ax.set_xlabel('Epoch', fontsize=12)
    ax.set_ylabel('Loss (MSE)', fontsize=12)
    ax.set_title('Training and Validation Loss', fontsize=14, fontweight='bold')
    ax.legend(fontsize=11)
    ax.grid(True, alpha=0.3)
    
    for epoch in range(1, num_epochs + 1):
        train_loss = train_epoch(model, train_loader, criterion, optimizer, device)
        val_result = evaluate(model, val_loader, criterion, device)
        val_loss = val_result['loss']
        
        train_losses.append(train_loss)
        val_losses.append(val_loss)
        
        # Print every epoch
        print(f"Epoch {epoch:3d}/{num_epochs} | Train Loss: {train_loss:.6f} | Val Loss: {val_loss:.6f}")
        
        # Live plot update - gradually append data
        epochs_range = list(range(1, epoch + 1))
        line_train.set_data(epochs_range, train_losses)
        line_val.set_data(epochs_range, val_losses)
        
        # Update axis limits
        ax.set_xlim(0, num_epochs)
        ax.set_ylim(min(min(train_losses), min(val_losses)) * 0.9, 
                     max(max(train_losses), max(val_losses)) * 1.1)
        
        plt.tight_layout()
        plt.pause(0.01)
        
        # Early stopping
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            patience_counter = 0
            # Save best model
            torch.save(model.state_dict(), 'best_mlp.pt')
        else:
            patience_counter += 1
            if patience_counter >= patience:
                print(f"\n⏹️  Early stopping at epoch {epoch} (no improvement for {patience} epochs)")
                break
    
    plt.ioff()  # Turn off interactive mode
    
    # Load best model
    model.load_state_dict(torch.load('best_mlp.pt'))
    
    # ===== Evaluation =====
    print(f"\n📈 Evaluating on test set...")
    test_result = evaluate(model, test_loader, criterion, device)
    test_pred = test_result['predictions']
    test_targets = test_result['targets']
    
    # Compute metrics
    metrics = compute_metrics(test_pred, test_targets, preprocessor.scaler_target)
    
    print(f"\n📊 Test Metrics:")
    print(f"   ✓ MAE: {metrics['mae_watts']:.2f} W")
    print(f"   ✓ RMSE: {metrics['rmse_watts']:.2f} W")
    print(f"   ✓ MAPE: {metrics['mape_percent']:.2f} %")
    
    # Display final plots
    print(f"\n📈 Displaying final results...")
    plot_results(train_losses, val_losses, test_pred, test_targets, preprocessor.scaler_target)
    
    # Save model
    output_dir = Path(OUTPUT_CONFIG['output_dir'])
    output_dir.mkdir(parents=True, exist_ok=True)
    model_path = output_dir / 'best_mlp.pt'
    print(f"💾 Model saved to {model_path}")
    
    print(f"\n✅ Training complete!")
    print(f"="*70 + "\n")


if __name__ == '__main__':
    main()
