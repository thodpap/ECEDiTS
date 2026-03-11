import torch
import torch.nn as nn

PARAMETER = 600
class CNNPrototype(nn.Module):
    def __init__(self, input_channels: int = 1, num_outputs: int = 1):
        super().__init__()

        self.features = nn.Sequential(
            nn.Conv1d(input_channels, PARAMETER, kernel_size=3, stride=1, padding=1),
            nn.ReLU(inplace=True),
            # nn.BatchNorm1d(PARAMETER),
            nn.Conv1d(PARAMETER, PARAMETER//2, kernel_size=3, stride=1, padding=1),
            nn.ReLU(inplace=True),
            # nn.BatchNorm1d(PARAMETER//2),
            nn.Conv1d(PARAMETER//2, PARAMETER//4, kernel_size=3, stride=1, padding=1),
            nn.ReLU(inplace=True),
            nn.AdaptiveAvgPool1d(1),
        )

        self.regressor = nn.Sequential(
            nn.Flatten(),
            nn.Linear(PARAMETER//4, PARAMETER//8),
            nn.ReLU(inplace=True),
            nn.Linear(PARAMETER//8, num_outputs),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        # expected input shape: [batch, 1, num_features]
        x = self.features(x)
        x = self.regressor(x)
        return x
