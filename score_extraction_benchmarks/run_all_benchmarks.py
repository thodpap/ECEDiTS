import csv
import os
import time
import pandas as pd
import matplotlib.pyplot as plt
import sys

# Add subfolders to path for imports
sys.path.append(os.path.dirname(__file__))
from fuzzy_matching.fuzzy_benchmark import benchmark_fuzzy
from embeddings.embeddings_benchmark import EmbeddingMatcher, run_benchmark as run_embedding_benchmark
from local_llm.local_llm_benchmark import benchmark_local_llm
from api_llm.api_llm_benchmark import benchmark_api_llm

def load_ground_truth(path):
    return pd.read_csv(path)

def calculate_metrics(results, gt_df):
    count = len(results)
    if count == 0:
        return {"Score Finding Accuracy": 0, "Name Finding Accuracy": 0, "Top-3": 0, "Mean score error": 0, "Latency": 0}
        
    # Create lookup map from ground truth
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
            
        if res['top1_name'] == actual_name:
            top1_name_correct += 1
        
        if actual_name in res['top3_names']:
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

def save_individual_results(results, folder, method_name):
    df = pd.DataFrame(results)
    # Ensure top3_names is saved as a string/list properly
    if 'top3_names' in df.columns:
        df['top3_names'] = df['top3_names'].apply(lambda x: "|".join(x) if isinstance(x, list) else x)
    path = os.path.join(os.path.dirname(__file__), folder, f"{method_name}_results.csv")
    df.to_csv(path, index=False)
    print(f"📄 Saved detailed results to {path}")

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    cpu_csv = os.path.join(base_dir, "benchmarks_source/passmark/cpu_benchmark_list.csv")
    
    # Merge GPU lists for comprehensive coverage
    desktop_gpu_csv = os.path.join(base_dir, "benchmarks_source/nanoreview/desktop_gpu_nanoreview.csv")
    laptop_gpu_csv = os.path.join(base_dir, "benchmarks_source/nanoreview/laptop_gpu_nanoreview.csv")
    gpu_csv = os.path.join(base_dir, "benchmarks_source/nanoreview/combined_gpu_benchmarks.csv")
    
    if os.path.exists(desktop_gpu_csv) and os.path.exists(laptop_gpu_csv):
        df_d = pd.read_csv(desktop_gpu_csv)
        df_l = pd.read_csv(laptop_gpu_csv)
        combined_gpu = pd.concat([df_d, df_l]).drop_duplicates(subset='gpu_name')
        combined_gpu.to_csv(gpu_csv, index=False)
        print(f"📊 Created combined GPU benchmark list at {gpu_csv}")
    else:
        gpu_csv = desktop_gpu_csv # Fallback
    
    cpu_test = os.path.join(base_dir, "test_data/cpus_sample.txt")
    gpu_test = os.path.join(base_dir, "test_data/gpus_sample.txt")
    cpu_gt_path = os.path.join(base_dir, "test_data/cpus_ground_truth.csv")
    gpu_gt_path = os.path.join(base_dir, "test_data/gpus_ground_truth.csv")
    
    cpu_gt = load_ground_truth(cpu_gt_path)
    gpu_gt = load_ground_truth(gpu_gt_path)
    
    methods = ["Fuzzy Matching", "Local LLM", "API LLM", "Embeddings-TFIDF", "Embeddings-Word2Vec", "Embeddings-BERT"]
    all_metrics = []
    
    print("🚀 Starting Benchmarks...")
    
    # 1. Fuzzy Matching
    print("--- Running Fuzzy Matching ---")
    cpu_res = benchmark_fuzzy(cpu_test, cpu_csv, "CPU Name", "CPU Mark")
    gpu_res = benchmark_fuzzy(gpu_test, gpu_csv, "gpu_name", "geekbench_opencl")
    save_individual_results(cpu_res + gpu_res, "fuzzy_matching", "fuzzy")
    cpu_metrics = calculate_metrics(cpu_res, cpu_gt)
    gpu_metrics = calculate_metrics(gpu_res, gpu_gt)
    # Average CPU and GPU metrics
    combined = {k: (cpu_metrics[k] + gpu_metrics[k]) / 2 for k in cpu_metrics}
    all_metrics.append({"Method": "Fuzzy string matching", "External API": "No", **combined})
    
    # 2. Local LLM
    print("--- Running Local LLM ---")
    cpu_res = benchmark_local_llm(cpu_test, cpu_csv, 'cpu', "CPU Name", "CPU Mark")
    gpu_res = benchmark_local_llm(gpu_test, gpu_csv, 'gpu', "gpu_name", "geekbench_opencl")
    save_individual_results(cpu_res + gpu_res, "local_llm", "local_llm")
    cpu_metrics = calculate_metrics(cpu_res, cpu_gt)
    gpu_metrics = calculate_metrics(gpu_res, gpu_gt)
    combined = {k: (cpu_metrics[k] + gpu_metrics[k]) / 2 for k in cpu_metrics}
    all_metrics.append({"Method": "Local LLM", "External API": "No", **combined})

    # 3. API LLM
    print("--- Running API LLM ---")
    cpu_res = benchmark_api_llm(cpu_test, cpu_csv, 'cpu', "CPU Name", "CPU Mark")
    gpu_res = benchmark_api_llm(gpu_test, gpu_csv, 'gpu', "gpu_name", "geekbench_opencl")
    save_individual_results(cpu_res + gpu_res, "api_llm", "api_llm")
    cpu_metrics = calculate_metrics(cpu_res, cpu_gt)
    gpu_metrics = calculate_metrics(gpu_res, gpu_gt)
    combined = {k: (cpu_metrics[k] + gpu_metrics[k]) / 2 for k in cpu_metrics}
    all_metrics.append({"Method": "API LLM", "External API": "Yes", **combined})

    # 4. Embeddings
    print("--- Running Embeddings (TF-IDF, Word2Vec, BERT) ---")
    # CPU
    cpu_candidates = []
    with open(cpu_csv, 'r') as f: cpu_candidates = list(csv.DictReader(f))
    cpu_matcher = EmbeddingMatcher(cpu_candidates, "CPU Name")
    cpu_matcher.prepare_tfidf()
    cpu_matcher.prepare_word2vec()
    cpu_matcher.prepare_bert()
    
    # GPU
    gpu_candidates = []
    with open(gpu_csv, 'r') as f: gpu_candidates = list(csv.DictReader(f))
    gpu_matcher = EmbeddingMatcher(gpu_candidates, "gpu_name")
    gpu_matcher.prepare_tfidf()
    gpu_matcher.prepare_word2vec()
    gpu_matcher.prepare_bert()
    
    for emb_type in ["tfidf", "word2vec", "bert"]:
        cpu_res = run_embedding_benchmark(cpu_matcher, emb_type, cpu_test, "CPU Name", "CPU Mark")
        gpu_res = run_embedding_benchmark(gpu_matcher, emb_type, gpu_test, "gpu_name", "geekbench_opencl")
        save_individual_results(cpu_res + gpu_res, "embeddings", emb_type)
        cpu_metrics = calculate_metrics(cpu_res, cpu_gt)
        gpu_metrics = calculate_metrics(gpu_res, gpu_gt)
        combined = {k: (cpu_metrics[k] + gpu_metrics[k]) / 2 for k in cpu_metrics}
        all_metrics.append({"Method": f"Embeddings ({emb_type})", "External API": "Optional", **combined})

    # Create Final Table
    df = pd.DataFrame(all_metrics)
    results_path = os.path.join(base_dir, "results/benchmark_results.csv")
    df.to_csv(results_path, index=False)
    
    # Print Table
    print("\n=== Final Benchmark Results ===")
    print(df.to_string(index=False))
    
    # Plotting
    plt.figure(figsize=(12, 6))
    df_plot = df.set_index("Method")
    df_plot[["Score Finding Accuracy", "Name Finding Accuracy", "Top-3"]].plot(kind="bar", ax=plt.gca())
    plt.title("Score and Name Extraction Accuracy by Method")
    plt.ylabel("Accuracy")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plot_accuracy_path = os.path.join(base_dir, "results/accuracy_plot.png")
    plt.savefig(plot_accuracy_path)
    
    plt.figure(figsize=(12, 6))
    df_plot["Latency"].plot(kind="bar", color='orange')
    plt.title("Average Latency by Method (ms)")
    plt.ylabel("Latency (ms)")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plot_latency_path = os.path.join(base_dir, "results/latency_plot.png")
    plt.savefig(plot_latency_path)

    print(f"\n✅ Benchmarking complete. Results saved in {os.path.join(base_dir, 'results/')}")

if __name__ == "__main__":
    main()
