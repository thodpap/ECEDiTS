import torch

import torch.nn as nn


class ParallelMLPs(nn.Module):
    """
    Multi-level MLP architecture with four parallel MLPs that feed into a final MLP.
    """
    
    def __init__(self, input_size, hidden_size=64, output_size=1, num_parallel=4):
        super(ParallelMLPs, self).__init__()
        
        # Four parallel MLPs
        self.parallel_mlps = nn.ModuleList([
            nn.Sequential(
                nn.Linear(input_size, hidden_size),
                nn.ReLU(),
                nn.Linear(hidden_size, hidden_size // 2),
                nn.ReLU(),
                nn.Linear(hidden_size // 2, 1)
            )
            for _ in range(num_parallel)
        ])
        
        # Final MLP that takes outputs from parallel MLPs + additional inputs
        # If additional_input_size is needed, adjust accordingly
        final_input_size = num_parallel  # 4 outputs from parallel MLPs
        self.final_mlp = nn.Sequential(
            nn.Linear(final_input_size, hidden_size),
            nn.ReLU(),
            nn.Linear(hidden_size, hidden_size // 2),
            nn.ReLU(),
            nn.Linear(hidden_size // 2, output_size)
        )
    
    def forward(self, x, additional_inputs=None):
        """
        Args:
            x: Input tensor of shape (batch_size, input_size)
            additional_inputs: Optional additional inputs to concatenate
        
        Returns:
            Output tensor of shape (batch_size, output_size)
        """
        # Pass input through all parallel MLPs
        parallel_outputs = [mlp(x) for mlp in self.parallel_mlps]
        
        # Concatenate outputs from parallel MLPs
        combined = torch.cat(parallel_outputs, dim=1)
        
        # Optionally concatenate additional inputs
        if additional_inputs is not None:
            combined = torch.cat([combined, additional_inputs], dim=1)
        
        # Pass through final MLP
        output = self.final_mlp(combined)
        
        return output


# Example usage
if __name__ == "__main__":
    model = ParallelMLPs(input_size=10, hidden_size=64, output_size=1, num_parallel=4)
    
    x = torch.randn(32, 10)  # Batch of 32 samples
    output = model(x)
    
    print(f"Output shape: {output.shape}")  # Should be (32, 1)