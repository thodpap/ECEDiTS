import csv
import os
import time
import pandas as pd
import sys

# Add subfolders to path for imports
sys.path.append(os.path.dirname(__file__))
from fuzzy_matching.fuzzy_benchmark import benchmark_fuzzy
from embeddings.embeddings_benchmark import EmbeddingMatcher, run_benchmark as run_embedding_benchmark
from local_llm.local_llm_benchmark import benchmark_local_llm as benchmark_ministral
from local_llm_qwen.local_llm_benchmark import benchmark_local_llm as benchmark_qwen

def load_ground_truth(path):
    return pd.read_csv(path)

def calculate_metrics(results, gt_df):
    count = len(results)
    if count == 0:
        return {"Score Finding Accuracy": 0, "Name Finding Accuracy": 0, "Top-3": 0, "Mean score error": 0, "Latency": 0}
        
    gt_map = {row['User Input']: row for _, row in gt_df.iterrows()}
    
    top1_name_correct = 0
    score_exact_match = 0
    top3_correct = 0
    score_errors = []
    latencies = []
    
    for res in results:
        q = res['query']
        if q not in gt_map:
            continue
            
        actual_name = gt_map[q]['Ground Truth Name']
        actual_score = float(gt_map[q]['Ground Truth Score'])
            
        if str(res['top1_name']).lower() == str(actual_name).lower():
            top1_name_correct += 1
        
        if str(actual_name).lower() in [str(n).lower() for n in res['top3_names']]:
            top3_correct += 1
            
        try:
            val = str(res['top1_score']).replace(',', '')
            pred_score = float(val) if val and val != 'nan' and val != '-1' else 0
        except:
            pred_score = 0
            
        if pred_score == actual_score and actual_score > 0:
            score_exact_match += 1
            
        if actual_score > 0 and pred_score > 0:
            score_errors.append(abs(pred_score - actual_score))
        latencies.append(res['latency'])
        
    valid_count = len([r for r in results if r['query'] in gt_map])
    if valid_count == 0: return {"Score Finding Accuracy": 0, "Name Finding Accuracy": 0, "Top-3": 0, "Mean score error": 0, "Latency": 0}
    
    return {
        "Score Finding Accuracy": score_exact_match / valid_count,
        "Name Finding Accuracy": top1_name_correct / valid_count,
        "Top-3": top3_correct / valid_count,
        "Mean score error": sum(score_errors) / len(score_errors) if score_errors else 0,
        "Latency": sum(latencies) / valid_count
    }

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    # CPU now uses PassMark
    cpu_csv = os.path.join(base_dir, "benchmarks_source/passmark/cpu_benchmark_list.csv")
    gpu_csv = os.path.join(base_dir, "benchmarks_source/nanoreview/combined_gpu_benchmarks.csv")
    
    cpu_test = os.path.join(base_dir, "test_data/cpus.txt")
    gpu_test = os.path.join(base_dir, "test_data/gpus.txt")
    cpu_gt_path = os.path.join(base_dir, "test_data/cpus_ground_truth.csv")
    gpu_gt_path = os.path.join(base_dir, "test_data/gpus_ground_truth.csv")
    
    cpu_gt = load_ground_truth(cpu_gt_path)
    gpu_gt = load_ground_truth(gpu_gt_path)
    
    all_metrics = []
    print("🚀 Starting Non-API Benchmarks (Fuzzy, Local LLM Ministral & Qwen, Embeddings)...")
    print(f"📊 Using PASSMARK for CPUs and NANOREVIEW for GPUs.")
    
    # 1. Fuzzy Matching
    print("--- Running Fuzzy Matching ---")
    cpu_res = benchmark_fuzzy(cpu_test, cpu_csv, "CPU Name", "CPU Mark")
    gpu_res = benchmark_fuzzy(gpu_test, gpu_csv, "gpu_name", "geekbench_opencl")
    cpu_m = calculate_metrics(cpu_res, cpu_gt)
    gpu_m = calculate_metrics(gpu_res, gpu_gt)
    combined = {k: (cpu_m[k] + gpu_m[k]) / 2 for k in cpu_m}
    all_metrics.append({"Method": "Fuzzy string matching", **combined})
    
    # 2. Local LLM Ministral
    print("--- Running Local LLM (Ministral-3:3b) ---")
    cpu_res = benchmark_ministral(cpu_test, cpu_csv, 'cpu', "CPU Name", "CPU Mark")
    gpu_res = benchmark_ministral(gpu_test, gpu_csv, 'gpu', "gpu_name", "geekbench_opencl")
    cpu_m = calculate_metrics(cpu_res, cpu_gt)
    gpu_m = calculate_metrics(gpu_res, gpu_gt)
    combined = {k: (cpu_m[k] + gpu_m[k]) / 2 for k in cpu_m}
    all_metrics.append({"Method": "Local LLM (Ministral-3:3b)", **combined})

    # 3. Local LLM Qwen
    print("--- Running Local LLM (Qwen-2.5:7b) ---")
    cpu_res = benchmark_qwen(cpu_test, cpu_csv, 'cpu', "CPU Name", "CPU Mark")
    gpu_res = benchmark_qwen(gpu_test, gpu_csv, 'gpu', "gpu_name", "geekbench_opencl")
    cpu_m = calculate_metrics(cpu_res, cpu_gt)
    gpu_m = calculate_metrics(gpu_res, gpu_gt)
    combined = {k: (cpu_m[k] + gpu_m[k]) / 2 for k in cpu_m}
    all_metrics.append({"Method": "Local LLM (Qwen-2.5:7b)", **combined})

    # 4. Embeddings
    print("--- Running Embeddings (TF-IDF, Word2Vec, BERT) ---")
    cpu_candidates = []
    with open(cpu_csv, 'r') as f: cpu_candidates = list(csv.DictReader(f))
    cpu_matcher = EmbeddingMatcher(cpu_candidates, "CPU Name")
    cpu_matcher.prepare_tfidf()
    cpu_matcher.prepare_word2vec()
    cpu_matcher.prepare_bert()
    
    gpu_candidates = []
    with open(gpu_csv, 'r') as f: gpu_candidates = list(csv.DictReader(f))
    gpu_matcher = EmbeddingMatcher(gpu_candidates, "gpu_name")
    gpu_matcher.prepare_tfidf()
    gpu_matcher.prepare_word2vec()
    gpu_matcher.prepare_bert()
    
    for emb_type in ["tfidf", "word2vec", "bert"]:
        print(f"  > Testing {emb_type}...")
        cpu_res = run_embedding_benchmark(cpu_matcher, emb_type, cpu_test, "CPU Name", "CPU Mark", cpu_candidates)
        gpu_res = run_embedding_benchmark(gpu_matcher, emb_type, gpu_test, "gpu_name", "geekbench_opencl", gpu_candidates)
        cpu_m = calculate_metrics(cpu_res, cpu_gt)
        gpu_m = calculate_metrics(gpu_res, gpu_gt)
        combined = {k: (cpu_m[k] + gpu_m[k]) / 2 for k in cpu_m}
        all_metrics.append({"Method": f"Embeddings ({emb_type})", **combined})

    df_final = pd.DataFrame(all_metrics)
    print("\n=== Non-API Benchmark Results ===\n", df_final.to_string(index=False))

    # Generate Comparative Plots
    import matplotlib.pyplot as plt
    import seaborn as sns

    plt.figure(figsize=(12, 6))
    sns.set_style("whitegrid")
    
    # Accuracy Plot
    ax1 = sns.barplot(x="Method", y="Score Finding Accuracy", data=df_final, palette="viridis")
    plt.title("Score Extraction Accuracy by Method (Extreme Stress Test)", fontsize=14)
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
    os.makedirs(os.path.dirname(plot_path), exist_ok=True)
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

if __name__ == "__main__":
    main()
