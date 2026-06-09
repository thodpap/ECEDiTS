import torch
import torch.nn as nn

class PowerMLP(nn.Module):
    def __init__(self, in_feats: int, hidden: int = 128, dropout: float = 0.3,
                 use_batchnorm: bool = False, arch: str = "b"):
        super().__init__()
        layers = []
        if arch == "a":
            # Architecture (a): in -> n -> n//2 -> n//4 -> 1
            n = hidden
            layers.extend([
                nn.Linear(in_feats, n),
                nn.BatchNorm1d(n) if use_batchnorm else nn.Identity(),
                nn.ReLU(),
                nn.Dropout(dropout) if dropout > 0 else nn.Identity(),
                
                nn.Linear(n, n // 2),
                nn.BatchNorm1d(n // 2) if use_batchnorm else nn.Identity(),
                nn.ReLU(),
                nn.Dropout(dropout) if dropout > 0 else nn.Identity(),
                
                nn.Linear(n // 2, n // 4),
                nn.BatchNorm1d(n // 4) if use_batchnorm else nn.Identity(),
                nn.ReLU(),
                nn.Dropout(dropout) if dropout > 0 else nn.Identity(),
                
                nn.Linear(n // 4, 1)
            ])
        else:
            # Architecture (b): in -> n -> n -> 1
            layers.extend([
                nn.Linear(in_feats, hidden),
                nn.BatchNorm1d(hidden) if use_batchnorm else nn.Identity(),
                nn.ReLU(),
                nn.Dropout(dropout) if dropout > 0 else nn.Identity(),
                
                nn.Linear(hidden, hidden),
                nn.BatchNorm1d(hidden) if use_batchnorm else nn.Identity(),
                nn.ReLU(),
                nn.Dropout(dropout) if dropout > 0 else nn.Identity(),
                
                nn.Linear(hidden, 1)
            ])
        self.net = nn.Sequential(*layers)

    def forward(self, data):
        return self.net(data)