import torch
import torch.nn as nn

class CNNPrototype(nn.Module):
    def __init__(self, input_channels: int = 1, num_outputs: int = 1):
        super().__init__()

        self.features = nn.Sequential(
            # First Conv Block: 1 -> 512 filters
            nn.Conv1d(input_channels, 512, kernel_size=3, stride=1, padding=1),
            nn.BatchNorm1d(512),
            nn.ReLU(inplace=True),
            
            # Second Conv Block: 512 -> 64 filters
            nn.Conv1d(512, 64, kernel_size=3, stride=1, padding=1),
            nn.BatchNorm1d(64),
            nn.ReLU(inplace=True),
            
            # Third Conv Block: 64 -> 512 filters
            nn.Conv1d(64, 512, kernel_size=3, stride=1, padding=1),
            nn.BatchNorm1d(512),
            nn.ReLU(inplace=True),
            
            # Global Average Pooling
            nn.AdaptiveAvgPool1d(1),
        )

        self.regressor = nn.Sequential(
            nn.Flatten(),
            # Regressor: 512 -> 64
            nn.Linear(512, 64),
            nn.ReLU(inplace=True),
            # Output layer: 64 -> 1
            nn.Linear(64, num_outputs),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # Expected input shape: [batch, 1, num_features]
        x = self.features(x)
        x = self.regressor(x)
        return x
