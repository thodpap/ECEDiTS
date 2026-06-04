import os
import pandas as pd
import sys

# Add subfolders to path for imports
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))
from embeddings.worse_embeddings import run_worse_benchmark
from run_all_benchmarks import calculate_metrics

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    cpu_csv = os.path.join(base_dir, "../benchmarks_source/nanoreview/desktop_cpu_nanoreview.csv")
    gpu_csv = os.path.join(base_dir, "../benchmarks_source/nanoreview/combined_gpu_benchmarks.csv")
    
    cpu_test = os.path.join(base_dir, "../test_data/cpus.txt")
    gpu_test = os.path.join(base_dir, "../test_data/gpus.txt")
    cpu_gt_path = os.path.join(base_dir, "../test_data/cpus_ground_truth.csv")
    gpu_gt_path = os.path.join(base_dir, "../test_data/gpus_ground_truth.csv")
    
    cpu_gt = pd.read_csv(cpu_gt_path)
    gpu_gt = pd.read_csv(gpu_gt_path)
    
    modes = ['dumb_counts', 'noisy_chars', 'brand_only']
    all_results = []
    
    print("📉 Running 'Intentionally Worse' Benchmarks...")
    
    for mode in modes:
        cpu_res = run_worse_benchmark(cpu_test, cpu_csv, "CPU Name", "CPU Mark", mode=mode)
        gpu_res = run_worse_benchmark(gpu_test, gpu_csv, "gpu_name", "geekbench_opencl", mode=mode)
        
        cpu_m = calculate_metrics(cpu_res, cpu_gt)
        gpu_m = calculate_metrics(gpu_res, gpu_gt)
        
        combined = {k: (cpu_m[k] + gpu_m[k]) / 2 for k in cpu_m}
        all_results.append({"Method": f"Worse Embeddings ({mode})", **combined})

    # Get original TF-IDF results for comparison (hardcoded for brevity if not found)
    results_csv = os.path.join(base_dir, "../results/benchmark_results.csv")
    if os.path.exists(results_csv):
        orig_df = pd.read_csv(results_csv)
        tfidf_row = orig_df[orig_df['Method'] == 'Embeddings (tfidf)'].iloc[0].to_dict()
        all_results.append(tfidf_row)
    
    df = pd.DataFrame(all_results)
    print("\n=== Comparison: Good vs Worse Embeddings ===")
    print(df[['Method', 'Name Finding Accuracy', 'Score Finding Accuracy', 'Latency']].to_string(index=False))

if __name__ == "__main__":
    main()
