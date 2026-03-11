import torch
import torch.nn as nn
from torch_geometric.data import Data

class PowerMLP(nn.Module):
    def __init__(self, in_feats: int, hidden: int = 128, dropout: float = 0.3,
                 use_batchnorm: bool = False):
        super().__init__()
        layers = [
            nn.Linear(in_feats, hidden),
            nn.BatchNorm1d(hidden) if use_batchnorm else nn.Identity(),
            nn.ReLU(),
            nn.Dropout(dropout) if dropout > 0 else nn.Identity(),
            nn.Linear(hidden, hidden//2),
            nn.BatchNorm1d(hidden//2) if use_batchnorm else nn.Identity(),
            nn.ReLU(),
            nn.Dropout(dropout) if dropout > 0 else nn.Identity(),
            nn.Linear(hidden//2, hidden//4),
            nn.BatchNorm1d(hidden//4) if use_batchnorm else nn.Identity(),
            nn.ReLU(),
            nn.Dropout(dropout) if dropout > 0 else nn.Identity(),
            nn.Linear(hidden//4,1)
        ]
        self.net = nn.Sequential(*layers)

    def forward(self, data):
        return self.net(data)