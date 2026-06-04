import csv
import os
import time
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import sys
import numpy as np

# Add subfolders to path for imports
sys.path.append(os.path.dirname(__file__))
from fuzzy_matching.fuzzy_benchmark import benchmark_fuzzy
from embeddings.embeddings_benchmark import EmbeddingMatcher, run_benchmark as run_embedding_benchmark
from local_llm.local_llm_benchmark import benchmark_local_llm as benchmark_ministral
from local_llm_qwen.local_llm_benchmark import benchmark_local_llm as benchmark_qwen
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

def save_individual_results(results, folder, method_name, gt_df=None):
    df = pd.DataFrame(results)
    
    if gt_df is not None:
        gt_map = {row['User Input']: row for _, row in gt_df.iterrows()}
        df['ground_truth_name'] = df['query'].apply(lambda x: gt_map.get(x, {}).get('Ground Truth Name', 'N/A'))
        df['ground_truth_score'] = df['query'].apply(lambda x: gt_map.get(x, {}).get('Ground Truth Score', -1))
        
        def check_correct(row):
            try:
                pred_s = float(str(row['top1_score']).replace(',', ''))
                gt_s = float(str(row['ground_truth_score']).replace(',', ''))
                return pred_s == gt_s
            except:
                return False
        
        df['score_correct'] = df.apply(check_correct, axis=1)
        df['name_correct'] = df.apply(lambda row: str(row['top1_name']).lower() == str(row['ground_truth_name']).lower(), axis=1)

    if 'top3_names' in df.columns:
        df['top3_names'] = df['top3_names'].apply(lambda x: "|".join(x) if isinstance(x, list) else x)
    
    out_dir = os.path.join(os.path.dirname(__file__), folder)
    os.makedirs(out_dir, exist_ok=True)
    
    path = os.path.join(out_dir, f"{method_name}_results.csv")
    df.to_csv(path, index=False)
    
    # Save a small markdown report
    report_path = os.path.join(out_dir, f"{method_name}_report.md")
    with open(report_path, 'w') as f:
        f.write(f"# Analytical Report: {method_name}\n\n")
        if 'score_correct' in df.columns:
            acc = df['score_correct'].mean() * 100
            name_acc = df['name_correct'].mean() * 100
            f.write(f"- **Score Accuracy**: {acc:.2f}%\n")
            f.write(f"- **Name Accuracy**: {name_acc:.2f}%\n")
        f.write(f"- **Avg Latency**: {df['latency'].mean():.2f}ms\n\n")
        f.write("## Sample Failures (Top 5)\n\n")
        if 'score_correct' in df.columns:
            failures = df[~df['score_correct']].head(5)
            if not failures.empty:
                f.write("| Query | Predicted | Ground Truth | Comment |\n")
                f.write("| :--- | :--- | :--- | :--- |\n")
                for _, row in failures.iterrows():
                    f.write(f"| {row['query']} | {row['top1_name']} ({row['top1_score']}) | {row['ground_truth_name']} ({row['ground_truth_score']}) | {row.get('comment', 'N/A')} |\n")
            else:
                f.write("No failures found! 🎉\n")

    print(f"📄 Saved detailed results and report to {out_dir}")
    return df

def generate_heatmap(all_results_data, base_dir):
    if not all_results_data:
        return
        
    plot_data = []
    for method, df in all_results_data:
        temp = df[['query', 'score_correct']].copy()
        temp['Method'] = method
        plot_data.append(temp)
        
    combined = pd.concat(plot_data)
    combined = combined.drop_duplicates(subset=['Method', 'query'])
    pivot_df = combined.pivot(index='Method', columns='query', values='score_correct')
    pivot_df = pivot_df.astype(float)
    
    plt.figure(figsize=(20, 8))
    sns.heatmap(pivot_df, cmap='RdYlGn', cbar=False, linewidths=.5)
    plt.title('Score Extraction Accuracy: Method vs Query Entry (Green=Correct, Red=Incorrect)')
    plt.xlabel('Hardware Queries')
    plt.ylabel('Benchmarking Method')
    plt.xticks(rotation=90, fontsize=8)
    
    plot_path = os.path.join(base_dir, "results/accuracy_heatmap.png")
    os.makedirs(os.path.dirname(plot_path), exist_ok=True)
    plt.tight_layout()
    plt.savefig(plot_path)
    print(f"📈 Generated accuracy heatmap at {plot_path}")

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
    combined_gt = pd.concat([cpu_gt, gpu_gt])
    
    all_metrics = []
    all_results_data = []
    print("🚀 Starting Benchmarks...")
    
    # 1. Fuzzy Matching
    print("--- Running Fuzzy Matching ---")
    cpu_res = benchmark_fuzzy(cpu_test, cpu_csv, "CPU Name", "CPU Mark")
    gpu_res = benchmark_fuzzy(gpu_test, gpu_csv, "gpu_name", "geekbench_opencl")
    df = save_individual_results(cpu_res + gpu_res, "fuzzy_matching", "fuzzy", combined_gt)
    all_results_data.append(("Fuzzy", df))
    cpu_m = calculate_metrics(cpu_res, cpu_gt)
    gpu_m = calculate_metrics(gpu_res, gpu_gt)
    combined = {k: (cpu_m[k] + gpu_m[k]) / 2 for k in cpu_m}
    all_metrics.append({"Method": "Fuzzy string matching", "External API": "No", **combined})
    
    # 2. Local LLM Ministral
    print("--- Running Local LLM (Ministral-3:3b) ---")
    cpu_res = benchmark_ministral(cpu_test, cpu_csv, 'cpu', "CPU Name", "CPU Mark")
    gpu_res = benchmark_ministral(gpu_test, gpu_csv, 'gpu', "gpu_name", "geekbench_opencl")
    df = save_individual_results(cpu_res + gpu_res, "local_llm", "local_llm", combined_gt)
    all_results_data.append(("Local LLM (Ministral)", df))
    cpu_m = calculate_metrics(cpu_res, cpu_gt)
    gpu_m = calculate_metrics(gpu_res, gpu_gt)
    combined = {k: (cpu_m[k] + gpu_m[k]) / 2 for k in cpu_m}
    all_metrics.append({"Method": "Local LLM (Ministral)", "External API": "No", **combined})

    # 3. Local LLM Qwen
    print("--- Running Local LLM (Qwen-2.5:7b) ---")
    cpu_res = benchmark_qwen(cpu_test, cpu_csv, 'cpu', "CPU Name", "CPU Mark")
    gpu_res = benchmark_qwen(gpu_test, gpu_csv, 'gpu', "gpu_name", "geekbench_opencl")
    df = save_individual_results(cpu_res + gpu_res, "local_llm_qwen", "local_llm_qwen", combined_gt)
    all_results_data.append(("Local LLM (Qwen)", df))
    cpu_m = calculate_metrics(cpu_res, cpu_gt)
    gpu_m = calculate_metrics(gpu_res, gpu_gt)
    combined = {k: (cpu_m[k] + gpu_m[k]) / 2 for k in cpu_m}
    all_metrics.append({"Method": "Local LLM (Qwen)", "External API": "No", **combined})

    # 4. API LLM
    print("--- Running API LLM ---")
    cpu_res = benchmark_api_llm(cpu_test, cpu_csv, 'cpu', "CPU Name", "CPU Mark")
    gpu_res = benchmark_api_llm(gpu_test, gpu_csv, 'gpu', "gpu_name", "geekbench_opencl")
    df = save_individual_results(cpu_res + gpu_res, "api_llm", "api_llm", combined_gt)
    all_results_data.append(("API LLM", df))
    cpu_m = calculate_metrics(cpu_res, cpu_gt)
    gpu_m = calculate_metrics(gpu_res, gpu_gt)
    combined = {k: (cpu_m[k] + gpu_m[k]) / 2 for k in cpu_m}
    all_metrics.append({"Method": "API LLM", "External API": "Yes", **combined})

    # 5. Embeddings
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
        cpu_res = run_embedding_benchmark(cpu_matcher, emb_type, cpu_test, "CPU Name", "CPU Mark", cpu_candidates)
        gpu_res = run_embedding_benchmark(gpu_matcher, emb_type, gpu_test, "gpu_name", "geekbench_opencl", gpu_candidates)
        df = save_individual_results(cpu_res + gpu_res, "embeddings", emb_type, combined_gt)
        all_results_data.append((f"Embeddings ({emb_type})", df))
        cpu_m = calculate_metrics(cpu_res, cpu_gt)
        gpu_m = calculate_metrics(gpu_res, gpu_gt)
        combined = {k: (cpu_m[k] + gpu_m[k]) / 2 for k in cpu_m}
        all_metrics.append({"Method": f"Embeddings ({emb_type})", "External API": "Optional", **combined})

    df_final = pd.DataFrame(all_metrics)
    df_final.to_csv(os.path.join(base_dir, "results/benchmark_results.csv"), index=False)
    print("\n=== Final Benchmark Results ===\n", df_final.to_string(index=False))
    
    generate_heatmap(all_results_data, base_dir)

if __name__ == "__main__":
    main()
