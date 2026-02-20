import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import re
import seaborn as sns

from sklearn.decomposition import PCA

def power_consumption_chart(df, samples=5):
    # Randomly select 7 jobs from the dataset
    selected_df = df.sample(n=samples, random_state=42)

    # Plot their actual power usage over time based on the stringified list
    plt.figure(figsize=(12, 6))

    for idx, row in selected_df.iterrows():
        job_str = row["node_power_consumption"]
        job_power = np.fromstring(re.sub(r"[\[\],]", " ", job_str), sep=" ")
        # Calculate time difference in seconds and minutes
        start_time = pd.to_datetime(row["start_time"])
        end_time = pd.to_datetime(row["end_time"])
        time_diff_seconds = (end_time - start_time).total_seconds()
        time_diff_minutes = time_diff_seconds / 60
        print(f"Job {idx}: run_time={row['run_time']}, duration={time_diff_seconds:.1f}s ({time_diff_minutes:.1f}min), len(node_power_consumption)={len(job_str)}")
        plt.plot(range(len(job_power)), job_power, label=f"Job {idx}")

    plt.title("Power Consumption Over Time for 7 Random Jobs")
    plt.xlabel("Time (seconds)")
    plt.ylabel("Power (W)")
    plt.legend()
    plt.grid(True)
    plt.tight_layout()
    plt.show()
    
import matplotlib.pyplot as plt

def plot_target_distributions(train_df, val_df, future_test_df, target_col, y_train, y_val, y_future):
    plt.figure(figsize=(12, 6))
    plt.hist(train_df[target_col], bins=40, alpha=0.5, label='Train', color='blue')
    plt.hist(val_df[target_col], bins=40, alpha=0.5, label='Val', color='green')
    plt.hist(future_test_df[target_col], bins=40, alpha=0.5, label='Future', color='red')
    plt.legend()
    plt.title(f"Distribution of target variable '{target_col}' (Unscaled)")
    plt.show()

    plt.figure(figsize=(12, 6))
    plt.hist(y_train, bins=40, alpha=0.5, label='Train', color='blue')
    plt.hist(y_val, bins=40, alpha=0.5, label='Val', color='green')
    plt.hist(y_future, bins=40, alpha=0.5, label='Future', color='red')
    plt.legend()
    plt.title("Distribution of target variable (Scaled)")
    plt.show()

def plot_numeric_distributions(train_df, val_df, future_test_df, numeric_cols):
    for col in numeric_cols:
        plt.figure(figsize=(10, 4))
        sns.kdeplot(train_df[col], label='Train', fill=True)
        sns.kdeplot(val_df[col], label='Val', fill=True)
        sns.kdeplot(future_test_df[col], label='Future', fill=True)
        plt.title(f"Distribution of '{col}'")
        plt.legend()
        plt.show()

def plot_categorical_distributions(train_df, val_df, future_test_df, categorical_cols):
    for col in categorical_cols:
        plt.figure(figsize=(12, 4))
        train_counts = train_df[col].value_counts().sort_index()
        val_counts = val_df[col].value_counts().sort_index()
        future_counts = future_test_df[col].value_counts().sort_index()
        idx = sorted(set(train_counts.index) | set(val_counts.index) | set(future_counts.index))
        plt.bar([x+" (train)" for x in idx], [train_counts.get(x,0) for x in idx], alpha=0.5, label='Train')
        plt.bar([x+" (val)" for x in idx], [val_counts.get(x,0) for x in idx], alpha=0.5, label='Val')
        plt.bar([x+" (future)" for x in idx], [future_counts.get(x,0) for x in idx], alpha=0.5, label='Future')
        plt.title(f"Distribution of '{col}'")
        plt.legend()
        plt.xticks(rotation=90)
        plt.show()


def plot_pca_features(X_train, X_val, X_future):
    # Convert sparse matrices to dense for small subsets, or sample if too large
    X = np.vstack([
        X_train[:1000].todense(),
        X_val[:1000].todense(),
        X_future[:1000].todense(),
    ])
    y = (
        ["Train"] * min(1000, X_train.shape[0]) +
        ["Val"] * min(1000, X_val.shape[0]) +
        ["Future"] * min(1000, X_future.shape[0])
    )

    pca = PCA(n_components=2)
    X_2d = pca.fit_transform(X)
    plt.figure(figsize=(8,6))
    for split in ["Train", "Val", "Future"]:
        idx = [i for i, v in enumerate(y) if v == split]
        plt.scatter(X_2d[idx,0], X_2d[idx,1], label=split, alpha=0.5, s=10)
    plt.title("PCA of Features")
    plt.legend()
    plt.show()

def plot_corr_heatmap(train_df, numeric_cols):
    corr = train_df[numeric_cols].corr()
    plt.figure(figsize=(10,8))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm")
    plt.title("Correlation heatmap of numeric features")
    plt.show()

def plot_time_series(df, time_col, target_col, split_name):
    plt.figure(figsize=(12,5))
    plt.plot(df[time_col], df[target_col], marker='.', linestyle='-', alpha=0.5)
    plt.title(f"{split_name} Target Time Series")
    plt.xlabel(time_col)
    plt.ylabel(target_col)
    plt.show()
