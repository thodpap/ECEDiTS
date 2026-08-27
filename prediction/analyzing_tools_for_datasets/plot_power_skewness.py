import pandas as pd
import numpy as np
import re
import os
import sys
import matplotlib.pyplot as plt
import seaborn as sns

# Add mlp_approach to path to import constants
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'mlp_approach'))
from constants import TARGET_RAW

def _reduce_power(x):
    """Helper: convert '[1, 2, …]' strings → mean(float) or keep numeric."""
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(vals.mean())
    return np.nan if pd.isna(x) else float(x)

# Load dataset
input_csv = os.path.join(os.path.dirname(__file__), '..', 'datasets', 'job_table.csv')
print(f"Loading dataset from: {input_csv}")
df = pd.read_csv(input_csv)

# Apply power reduction
df[TARGET_RAW] = df[TARGET_RAW].apply(_reduce_power)

# Remove NaN values
df = df.dropna(subset=[TARGET_RAW])

# Define bins for the histogram (focusing heavily on the low end to show the skewness)
bins = [0, 100, 200, 300, 500, 1000, 2500, 5000, 10000, 25000, 50000, df[TARGET_RAW].max()]
labels = [
    '0-100W', '100-200W', '200-300W', '300-500W', '500-1kW', 
    '1k-2.5kW', '2.5k-5kW', '5k-10kW', '10k-25kW', '25k-50kW', '>50kW'
]

# Create a new column with the binned categories
df['power_bin'] = pd.cut(df[TARGET_RAW], bins=bins, labels=labels, right=False)

# Count the jobs in each bin
bin_counts = df['power_bin'].value_counts(sort=False)

# Plotting
plt.figure(figsize=(14, 7))
sns.set_theme(style="whitegrid")

# Create a bar plot using a vibrant palette
ax = sns.barplot(x=bin_counts.index, y=bin_counts.values, palette="viridis")

# Add data labels on top of the bars
for p in ax.patches:
    height = p.get_height()
    ax.annotate(f'{int(height):,}',
                (p.get_x() + p.get_width() / 2., height),
                ha='center', va='bottom',
                xytext=(0, 5), textcoords='offset points',
                fontsize=11, fontweight='bold', color='#333333')

# Customize titles and labels
plt.title("Distribution of Job Power Consumption (Watt)\nHighlighting the Extreme Skewness Towards Low-Power Jobs", fontsize=16, fontweight='bold', pad=20)
plt.xlabel("Power Consumption Intervals (Watts)", fontsize=14, labelpad=15)
plt.ylabel("Number of Jobs", fontsize=14, labelpad=15)
plt.xticks(rotation=45, ha='right', fontsize=12)
plt.yticks(fontsize=12)

# Format y-axis to show commas
ax.get_yaxis().set_major_formatter(plt.FuncFormatter(lambda x, loc: "{:,}".format(int(x))))

# Add a text box explaining the skewness
total_jobs = len(df)
low_power_jobs = bin_counts[['0-100W', '100-200W', '200-300W', '300-500W']].sum()
skew_percentage = (low_power_jobs / total_jobs) * 100

textstr = f'Total Jobs: {total_jobs:,}\nJobs < 500W: {low_power_jobs:,} ({skew_percentage:.1f}%)'
props = dict(boxstyle='round', facecolor='wheat', alpha=0.9, edgecolor='gray')
ax.text(0.70, 0.90, textstr, transform=ax.transAxes, fontsize=12,
        verticalalignment='top', bbox=props, fontweight='bold')

plt.tight_layout()

# Save the plot
output_path = os.path.join(os.path.dirname(__file__), 'dataset_skewness_plot.png')
plt.savefig(output_path, dpi=300, bbox_inches='tight')
print(f"\nPlot saved successfully to: {output_path}")

