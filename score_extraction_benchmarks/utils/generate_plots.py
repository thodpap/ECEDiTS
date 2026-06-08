import os
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

# Resolve base_dir to the parent directory of this utils folder
base_dir = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
csv_path = os.path.join(base_dir, "results/benchmark_results.csv")

if not os.path.exists(csv_path):
    print(f"Error: {csv_path} does not exist yet!")
    exit(1)

df_final = pd.read_csv(csv_path)

plt.figure(figsize=(12, 6))
sns.set_style("whitegrid")

# Accuracy Plot
ax1 = sns.barplot(x="Method", y="Score Finding Accuracy", data=df_final, palette="viridis")
plt.title("Score Extraction Accuracy by Method (300 Queries)", fontsize=14)
plt.ylabel("Accuracy (0.0 - 1.0)")
plt.xticks(rotation=45)
plt.ylim(0, 1.1)

# Add values on top
for p in ax1.patches:
    ax1.annotate(format(p.get_height(), '.2f'), 
                (p.get_x() + p.get_width() / 2., p.get_height()), 
                ha = 'center', va = 'center', 
                xytext = (0, 9), 
                textcoords = 'offset points')

plot_path = os.path.join(base_dir, "results/accuracy_comparison.png")
plt.tight_layout()
plt.savefig(plot_path)
print(f"📈 Generated accuracy comparison plot at {plot_path}")

# Latency Plot (Log Scale)
plt.figure(figsize=(12, 6))
ax2 = sns.barplot(x="Method", y="Latency", data=df_final, palette="magma")
ax2.set_yscale("log")
plt.title("Query Latency by Method (Log Scale)", fontsize=14)
plt.ylabel("Latency (ms) - Log Scale")
plt.xticks(rotation=45)

# Add raw values on top
for p in ax2.patches:
    ax2.annotate(format(p.get_height(), '.1f') + "ms", 
                (p.get_x() + p.get_width() / 2., p.get_height()), 
                ha = 'center', va = 'center', 
                xytext = (0, 9), 
                textcoords = 'offset points')

latency_path = os.path.join(base_dir, "results/latency_comparison.png")
plt.tight_layout()
plt.savefig(latency_path)
print(f"⏱️ Generated latency comparison plot at {latency_path}")
