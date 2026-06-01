import pandas as pd
import os

def check_mismatches(method):
    results_path = f"score_extraction_benchmarks/{method}/{method}_results.csv"
    cpu_gt = pd.read_csv("score_extraction_benchmarks/test_data/cpus_ground_truth.csv")
    gpu_gt = pd.read_csv("score_extraction_benchmarks/test_data/gpus_ground_truth.csv")
    gt = pd.concat([cpu_gt, gpu_gt])
    gt_map = {row['User Input']: row for _, row in gt.iterrows()}
    
    results = pd.read_csv(results_path)
    
    mismatches = []
    for _, res in results.iterrows():
        q = res['query']
        if q not in gt_map: continue
        
        actual_name = gt_map[q]['Ground Truth Name']
        actual_score = float(gt_map[q]['Ground Truth Score'])
        
        pred_name = res['top1_name']
        try:
            pred_score = float(str(res['top1_score']).replace(',', ''))
        except:
            pred_score = -1
            
        name_match = (pred_name == actual_name)
        score_match = (pred_score == actual_score)
        
        if name_match and not score_match:
            mismatches.append({
                "Query": q,
                "Name": pred_name,
                "Pred Score": pred_score,
                "Actual Score": actual_score,
                "Diff": abs(pred_score - actual_score)
            })
            
    return pd.DataFrame(mismatches)

print("--- TF-IDF Name Match but Score Mismatch ---")
print(check_mismatches("embeddings").to_string()) # TF-IDF is in embeddings results file usually? 
# Wait, run_all_benchmarks saves tfidf as embeddings/tfidf_results.csv

def check_file(path):
    if not os.path.exists(path): return
    results = pd.read_csv(path)
    cpu_gt = pd.read_csv("score_extraction_benchmarks/test_data/cpus_ground_truth.csv")
    gpu_gt = pd.read_csv("score_extraction_benchmarks/test_data/gpus_ground_truth.csv")
    gt = pd.concat([cpu_gt, gpu_gt])
    gt_map = {row['User Input']: row for _, row in gt.iterrows()}
    
    mismatches = []
    for _, res in results.iterrows():
        q = res['query']
        if q not in gt_map: continue
        actual_name = gt_map[q]['Ground Truth Name']
        actual_score = float(gt_map[q]['Ground Truth Score'])
        pred_name = res['top1_name']
        try: pred_score = float(str(res['top1_score']).replace(',', ''))
        except: pred_score = -1
        
        if pred_name == actual_name and pred_score != actual_score:
            mismatches.append({"Q": q, "Name": pred_name, "P_Score": pred_score, "A_Score": actual_score})
    return mismatches

print("\n--- TF-IDF Details ---")
m = check_file("score_extraction_benchmarks/embeddings/tfidf_results.csv")
for row in m: print(row)

print("\n--- Gemini Details ---")
m = check_file("score_extraction_benchmarks/api_llm/api_llm_results.csv")
for row in m: print(row)
