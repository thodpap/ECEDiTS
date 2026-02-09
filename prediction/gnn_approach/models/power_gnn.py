import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.data import Data
from torch_geometric.loader import DataLoader
from torch_geometric.nn import GCNConv

class PowerGNN(nn.Module):
    """2-layer residual GCN → MLP head."""

    def __init__(self, in_feats: int, hidden: int = 128, dropout: float = 0.25, use_batchnorm: bool = False):
        super().__init__()
        self.dropout = dropout
        self.use_bn = use_batchnorm

        self.embed = nn.Linear(in_feats, hidden)
        self.bn0 = nn.BatchNorm1d(hidden) if use_batchnorm else nn.Identity()

        self.gcn1 = GCNConv(hidden, hidden)
        self.bn1 = nn.BatchNorm1d(hidden) if use_batchnorm else nn.Identity()
        self.gcn2 = GCNConv(hidden, hidden)
        self.bn2 = nn.BatchNorm1d(hidden) if use_batchnorm else nn.Identity()

        self.head = nn.Sequential(
            nn.Linear(hidden, hidden * 2),
            nn.ReLU(),
            nn.Linear(hidden * 2, hidden // 2),
            nn.ReLU(),
            nn.Dropout(dropout) if dropout > 0 else nn.Identity(),
            nn.Linear(hidden // 2, 1),
        )

    def forward(self, data: Data):
        x = self.embed(data.x)
        x = self.bn0(x)
        x = F.relu(x)
        if self.dropout > 0:
            x = F.dropout(x, self.dropout, self.training)

        h = self.gcn1(x, data.edge_index)
        h = self.bn1(h)
        h = F.relu(h)
        if self.dropout > 0:
            h = F.dropout(h, self.dropout, self.training)

        h = self.gcn2(h, data.edge_index)
        h = self.bn2(h)
        h = F.relu(h)
        if self.dropout > 0:
            h = F.dropout(h, self.dropout, self.training)

        h = x + h  # residual connection
        return self.head(h)
