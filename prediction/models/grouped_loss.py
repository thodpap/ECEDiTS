import torch
import torch.nn as nn
from torch_geometric.data import Data

class GroupedLoss(nn.Module):
    def __init__(self, scaler, weights=(1.0, 1.0, 1.0), powers=(2, 2, 2)):
        super().__init__()
        self.weights = weights
        self.powers = powers
        self.scale = scaler.scale_[0]
        self.mean = scaler.mean_[0]

    def forward(self, pred: torch.Tensor, target: torch.Tensor):
        # Unscale predictions and targets (back to real-world Watts)
        pred_unscaled = pred * self.scale + self.mean
        target_unscaled = target * self.scale + self.mean

        loss = 0.0
        total = 0.0
        masks = [
            (target_unscaled < 961),
            (target_unscaled >= 961) & (target_unscaled < 1430),
            (target_unscaled >= 1430)
        ]
        groups = []
        for i, mask in enumerate(masks):
            if mask.any():
                err = torch.abs(pred[mask] - target[mask])
                group_loss = torch.mean(err ** self.powers[i]) * self.weights[i]
                groups.append(group_loss.item())
                loss += group_loss
                total += 1
        print(f"Grouped losses: {groups}  Total groups: {total}")
        return loss / max(total, 1)
