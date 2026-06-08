import sys
import os
import subprocess

# 1. Auto-reexecute using the project's virtual environment (.venv) if run with system python
venv_python = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.venv/bin/python"))
if sys.executable != venv_python and os.path.exists(venv_python):
    os.execv(venv_python, [venv_python] + sys.argv)

# 2. Auto-check and install missing benchmark dependencies in the virtual environment
try:
    import pandas
    import matplotlib
    import seaborn
    import rapidfuzz
    import sentence_transformers
    import sklearn
    import scipy
    import numpy
    import ollama
    import gensim
    import google.generativeai
except ImportError:
    print("📦 Installing/updating benchmark dependencies...")
    requirements_file = os.path.join(os.path.dirname(__file__), "requirements.txt")
    if os.path.exists(requirements_file):
        pip_cmd = [sys.executable, "-m", "pip", "install", "-r", requirements_file]
        uv_path = os.path.abspath(os.path.join(os.path.dirname(venv_python), "uv"))
        if os.path.exists(uv_path):
            pip_cmd = [uv_path, "pip", "install", "-r", requirements_file]
        elif subprocess.run(["command", "-v", "uv"], shell=True, capture_output=True).returncode == 0:
            pip_cmd = ["uv", "pip", "install", "-r", requirements_file, "--python", sys.executable]
        subprocess.run(pip_cmd, check=True)
        print("✅ Dependencies installed successfully! Restarting script...")
        os.execv(sys.executable, [sys.executable] + sys.argv)

import csv
import time
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np

sys.path.append(os.path.dirname(__file__))
from fuzzy_matching.fuzzy_benchmark import benchmark_fuzzy
from embeddings.embeddings_benchmark import EmbeddingMatcher, run_benchmark as run_embedding_benchmark
from local_llm.local_llm_benchmark import benchmark_local_llm as benchmark_ministral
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
    import argparse
    parser = argparse.ArgumentParser(description="Run benchmarks")
    parser.add_argument("--mode", type=str, choices=["all", "fuzzy", "local_llm", "api_llm", "embeddings", "compile_results"], default="all",
                        help="Benchmark mode to run")
    args = parser.parse_args()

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
    print(f"🚀 Starting Benchmarks (Mode: {args.mode})...")
    
    # 0. Compile Results from existing files
    if args.mode == "compile_results":
        print("--- Compiling Results from Existing Individual Files ---")
        configs = [
            ("Fuzzy string matching", "fuzzy_matching/fuzzy_results.csv", "No"),
            ("Local LLM (Ministral)", "local_llm/local_llm_results.csv", "No"),
            ("API LLM", "api_llm/api_llm_results.csv", "Yes"),
            ("Embeddings (tfidf)", "embeddings/tfidf_results.csv", "Optional"),
            ("Embeddings (word2vec)", "embeddings/word2vec_results.csv", "Optional"),
            ("Embeddings (bert)", "embeddings/bert_results.csv", "Optional")
        ]
        for display_name, rel_path, ext_api in configs:
            full_path = os.path.join(base_dir, rel_path)
            if os.path.exists(full_path):
                print(f"Loading {display_name} results from {rel_path}...")
                df = pd.read_csv(full_path)
                if 'score_correct' not in df.columns:
                    gt_map = {row['User Input']: row for _, row in combined_gt.iterrows()}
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
                all_results_data.append((display_name, df))
                records = df.to_dict('records')
                for r in records:
                    if 'top3_names' in r and isinstance(r['top3_names'], str):
                        r['top3_names'] = r['top3_names'].split('|')
                    elif 'top3_names' not in r:
                        r['top3_names'] = []
                cpu_queries = set(cpu_gt['User Input'])
                cpu_res = [r for r in records if r['query'] in cpu_queries]
                gpu_res = [r for r in records if r['query'] not in cpu_queries]
                cpu_m = calculate_metrics(cpu_res, cpu_gt)
                gpu_m = calculate_metrics(gpu_res, gpu_gt)
                combined = {k: (cpu_m[k] + gpu_m[k]) / 2 for k in cpu_m}
                all_metrics.append({"Method": display_name, "External API": ext_api, **combined})
            else:
                print(f"Skipping {display_name} (File {rel_path} not found)")

    # 1. Fuzzy Matching
    if args.mode in ["all", "fuzzy"]:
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
    if args.mode in ["all", "local_llm"]:
        print("--- Running Local LLM (Ministral-3:3b) ---")
        cpu_res = benchmark_ministral(cpu_test, cpu_csv, 'cpu', "CPU Name", "CPU Mark")
        gpu_res = benchmark_ministral(gpu_test, gpu_csv, 'gpu', "gpu_name", "geekbench_opencl")
        df = save_individual_results(cpu_res + gpu_res, "local_llm", "local_llm", combined_gt)
        all_results_data.append(("Local LLM (Ministral)", df))
        cpu_m = calculate_metrics(cpu_res, cpu_gt)
        gpu_m = calculate_metrics(gpu_res, gpu_gt)
        combined = {k: (cpu_m[k] + gpu_m[k]) / 2 for k in cpu_m}
        all_metrics.append({"Method": "Local LLM (Ministral)", "External API": "No", **combined})

    # 4. API LLM
    if args.mode in ["all", "api_llm"]:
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
    if args.mode in ["all", "embeddings"]:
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

    if all_metrics:
        df_final = pd.DataFrame(all_metrics)
        df_final.to_csv(os.path.join(base_dir, "results/benchmark_results.csv"), index=False)
        print("\n=== Final Benchmark Results ===\n", df_final.to_string(index=False))
        
        generate_heatmap(all_results_data, base_dir)

if __name__ == "__main__":
    main()
