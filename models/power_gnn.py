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

# class PowerGNN(nn.Module):
#     def __init__(self, 
#                  in_feats: int = 8,
#                  hidden: int = 128,
#                  dropout: float = 0.5,
#                  fc_hidden: int = 64, use_batchnorm: bool = False):
#         super(PowerGNN, self).__init__()
        
#         # Embedding layer
#         self.lin_in = nn.Linear(in_feats, hidden)
#         self.bn_in  = nn.BatchNorm1d(hidden)
#         self.dropout_in = nn.Dropout(dropout)
        
#         # GCN layers
#         self.gcn1 = GCNConv(hidden, hidden)
#         self.bn1  = BatchNorm(hidden)
        
#         self.gcn2 = GCNConv(hidden, hidden)
#         self.bn2  = BatchNorm(hidden)
        
#         # FC layers
#         self.lin_fc = nn.Linear(hidden, fc_hidden)
#         self.dropout_fc = nn.Dropout(dropout)
        
#         # Output
#         self.lin_out = nn.Linear(fc_hidden, 1)
        
#     def forward(self, data: Data):
#         # Embedding
#         x = self.lin_in(data.x)
#         x = self.bn_in(x)
#         x = F.relu(x)
#         x = self.dropout_in(x)
        
#         # GCN Layer 1
#         x1 = self.gcn1(x, data.edge_index)
#         x1 = self.bn1(x1)
#         x1 = F.relu(x1)
        
#         # GCN Layer 2 with residual
#         x2 = self.gcn2(x1, data.edge_index)
#         x2 = self.bn2(x2)
#         # residual connection
#         x = F.relu(x1 + x2)
        
#         # Global pooling to get graph-level embedding
#         x = global_mean_pool(x, data.batch)  # [num_graphs, hidden]
        
#         # Fully-connected layers
#         x = self.lin_fc(x)
#         x = F.relu(x)
#         x = self.dropout_fc(x)
        
#         # Output
#         out = self.lin_out(x)  # [num_graphs, 1]
#         return out

