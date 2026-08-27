import re
import matplotlib.pyplot as plt
import subprocess
import os

print("Running all predictions and saving plots...")
cmd = "python run_all_predictions.py"
process = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, text=True)

current_model = None
epochs = []
train_loss = []
val_loss = []
metric_name = "Loss"

for line in process.stdout:
    print(line, end="")
    
    if "▶ Running" in line:
        if current_model and len(epochs) > 0:
            plt.figure(figsize=(10,6))
            plt.plot(epochs, train_loss, label=f'Train {metric_name}')
            plt.plot(epochs, val_loss, label=f'Validation {metric_name}')
            plt.xlabel('Epochs')
            plt.ylabel(metric_name)
            plt.title(f'Training vs Validation for {current_model}')
            plt.legend()
            filename = f"All_Generated_Plots/{current_model.replace(' ', '_').replace('/', '_')}.png"
            plt.savefig(filename)
            plt.close()
            print(f"Saved plot to {filename}")
        
        # Reset for new model
        current_model = line.split("▶ Running ")[1].split(" ")[0].strip()
        epochs = []
        train_loss = []
        val_loss = []

    match = re.search(r"Epoch\s+(\d+)\s+\|\s+(\w+)_train=([\d.]+)\s+\|\s+\w+_val=([\d.]+)", line)
    if match:
        ep = int(match.group(1))
        metric = match.group(2)
        metric_name = metric
        tr = float(match.group(3))
        vl = float(match.group(4))
        epochs.append(ep)
        train_loss.append(tr)
        val_loss.append(vl)

# last model
if current_model and len(epochs) > 0:
    plt.figure(figsize=(10,6))
    plt.plot(epochs, train_loss, label=f'Train {metric_name}')
    plt.plot(epochs, val_loss, label=f'Validation {metric_name}')
    plt.xlabel('Epochs')
    plt.ylabel(metric_name)
    plt.title(f'Training vs Validation for {current_model}')
    plt.legend()
    filename = f"All_Generated_Plots/{current_model.replace(' ', '_').replace('/', '_')}.png"
    plt.savefig(filename)
    plt.close()
    print(f"Saved plot to {filename}")
