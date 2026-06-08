import pandas as pd
import os

base_dir = "/home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks"

print("Checking Passmark CPU list:")
passmark_path = os.path.join(base_dir, "benchmarks_source/passmark/cpu_benchmark_list.csv")
if os.path.exists(passmark_path):
    df = pd.read_csv(passmark_path)
    print("Passmark columns:", df.columns.tolist())
    print("Passmark size:", len(df))
    print(df.head(2))

print("\nChecking Nanoreview Desktop CPU list:")
nano_cpu_path = os.path.join(base_dir, "benchmarks_source/nanoreview/desktop_cpu_nanoreview.csv")
if os.path.exists(nano_cpu_path):
    df = pd.read_csv(nano_cpu_path)
    print("Nanoreview CPU columns:", df.columns.tolist())
    print("Nanoreview CPU size:", len(df))
    print(df.head(2))

print("\nChecking Combined GPU list:")
gpu_path = os.path.join(base_dir, "benchmarks_source/nanoreview/combined_gpu_benchmarks.csv")
if os.path.exists(gpu_path):
    df = pd.read_csv(gpu_path)
    print("GPU columns:", df.columns.tolist())
    print("GPU size:", len(df))
    print(df.head(2))
