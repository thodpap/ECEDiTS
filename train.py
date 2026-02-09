import torch
import torch.nn as nn
import torch.optim as optim
import torch.nn.functional as F
import numpy as np
import os

# Example: After each epoch or after a large operation
# Delete unused tensors and clear cache
if 'unused_tensor' in locals():
    del unused_tensor
torch.cuda.empty_cache()

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

def train_model(model, train_loader, val_loader, epochs=10):
    model.train()
    optimizer = optim.Adam(model.parameters(), lr=0.001)
    criterion = nn.CrossEntropyLoss()

    for epoch in range(epochs):
        for batch_idx, (data, target) in enumerate(train_loader):
            data, target = data.to(device), target.to(device)
            optimizer.zero_grad()
            output = model(data)
            loss = criterion(output, target)
            loss.backward()
            optimizer.step()

        # Validation
        model.eval()
        val_loss = 0
        correct = 0
        with torch.no_grad():
            for data, target in val_loader:
                data, target = data.to(device), target.to(device)
                output = model(data)
                val_loss += F.cross_entropy(output, target, reduction='sum').item()
                pred = output.argmax(dim=1, keepdim=True)
                correct += pred.eq(target.view_as(pred)).sum().item()
        val_loss /= len(val_loader)
        print(f"Epoch {epoch+1}/{epochs}, Training Loss: {loss.item():.4f}, Validation Loss: {val_loss:.4f}, Accuracy: {correct/len(val_loader):.4f}")

def test_model(model, test_loader):
    model.eval()
    test_loss = 0
    correct = 0
    with torch.no_grad():
        for data, target in test_loader:
            data, target = data.to(device), target.to(device)
            output = model(data)
            test_loss += F.cross_entropy(output, target, reduction='sum').item()
            pred = output.argmax(dim=1, keepdim=True)
            correct += pred.eq(target.view_as(pred)).sum().item()
    test_loss /= len(test_loader)
    print(f"Test Loss: {test_loss:.4f}, Accuracy: {correct/len(test_loader):.4f}")

if __name__ == "__main__":
    # Set the environment variable PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True before running your script
    os.environ["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"

    model = nn.Sequential(
        nn.Linear(784, 128),
        nn.ReLU(),
        nn.Linear(128, 64),
        nn.ReLU(),
        nn.Linear(64, 10)
    )

    train_loader = torch.utils.data.DataLoader(
        torch.utils.data.TensorDataset(
            torch.randn(60000, 784),
            torch.randint(0, 10, (60000,)),
        ),
        batch_size=32,
        shuffle=True,
    )

    val_loader = torch.utils.data.DataLoader(
        torch.utils.data.TensorDataset(
            torch.randn(10000, 784),
            torch.randint(0, 10, (10000,)),
        ),
        batch_size=32,
        shuffle=True,
    )

    test_loader = torch.utils.data.DataLoader(
        torch.utils.data.TensorDataset(
            torch.randn(10000, 784),
            torch.randint(0, 10, (10000,)),
        ),
        batch_size=32,
        shuffle=True,
    )

    train_model(model, train_loader, val_loader, epochs=10)
    test_model(model, test_loader)