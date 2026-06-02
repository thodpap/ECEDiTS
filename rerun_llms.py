import csv
import os
import time
import pandas as pd
import sys

# Ensure we can find the modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "score_extraction_benchmarks"))

from score_extraction_benchmarks.run_all_benchmarks import load_ground_truth, calculate_metrics, save_individual_results
from score_extraction_benchmarks.local_llm.local_llm_benchmark import benchmark_local_llm
from score_extraction_benchmarks.api_llm.api_llm_benchmark import benchmark_api_llm

def main():
    base_dir = "score_extraction_benchmarks"
    
    cpu_csv = os.path.join(base_dir, "benchmarks_source/passmark/cpu_benchmark_list.csv")
    gpu_csv = os.path.join(base_dir, "benchmarks_source/nanoreview/combined_gpu_benchmarks.csv")
    
    cpu_test = os.path.join(base_dir, "test_data/cpus.txt")
    gpu_test = os.path.join(base_dir, "test_data/gpus.txt")
    cpu_gt_path = os.path.join(base_dir, "test_data/cpus_ground_truth.csv")
    gpu_gt_path = os.path.join(base_dir, "test_data/gpus_ground_truth.csv")
    
    cpu_gt = load_ground_truth(cpu_gt_path)
    gpu_gt = load_ground_truth(gpu_gt_path)
    combined_gt = pd.concat([cpu_gt, gpu_gt])
    
    all_metrics = []
    
    print("🚀 Rerunning LLM Benchmarks (Local & API)...")
    
    # 1. Local LLM
    print("--- Running Local LLM ---")
    cpu_res = benchmark_local_llm(cpu_test, cpu_csv, 'cpu', "CPU Name", "CPU Mark")
    gpu_res = benchmark_local_llm(gpu_test, gpu_csv, 'gpu', "gpu_name", "geekbench_opencl")
    save_individual_results(cpu_res + gpu_res, "local_llm", "local_llm", combined_gt)
    cpu_metrics = calculate_metrics(cpu_res, cpu_gt)
    gpu_metrics = calculate_metrics(gpu_res, gpu_gt)
    combined = {k: (cpu_metrics[k] + gpu_metrics[k]) / 2 for k in cpu_metrics}
    all_metrics.append({"Method": "Local LLM", "External API": "No", **combined})

    # 2. API LLM
    print("--- Running API LLM ---")
    cpu_res = benchmark_api_llm(cpu_test, cpu_csv, 'cpu', "CPU Name", "CPU Mark")
    gpu_res = benchmark_api_llm(gpu_test, gpu_csv, 'gpu', "gpu_name", "geekbench_opencl")
    save_individual_results(cpu_res + gpu_res, "api_llm", "api_llm", combined_gt)
    cpu_metrics = calculate_metrics(cpu_res, cpu_gt)
    gpu_metrics = calculate_metrics(gpu_res, gpu_gt)
    combined = {k: (cpu_metrics[k] + gpu_metrics[k]) / 2 for k in cpu_metrics}
    all_metrics.append({"Method": "API LLM", "External API": "Yes", **combined})

    # Create Final Table for these two
    df = pd.DataFrame(all_metrics)
    print("\n=== LLM Benchmark Results ===")
    print(df.to_string(index=False))
    
    # Save overall summary
    df.to_csv("llm_benchmark_summary.csv", index=False)

if __name__ == "__main__":
    main()
