import pandas as pd
import os

def analyze_failures(method_folder, method_name, cpu_gt_path, gpu_gt_path):
    results_path = f"score_extraction_benchmarks/{method_folder}/{method_name}_results.csv"
    if not os.path.exists(results_path):
        print(f"File not found: {results_path}")
        return

    results = pd.read_csv(results_path)
    cpu_gt = pd.read_csv(cpu_gt_path)
    gpu_gt = pd.read_csv(gpu_gt_path)
    
    # Combined ground truth
    gt = pd.concat([cpu_gt, gpu_gt]).reset_index(drop=True)
    
    # Merge results with ground truth on query (assuming same order)
    # The run_all_benchmarks.py combines cpu and gpu results in that order
    if len(results) != len(gt):
        print(f"Warning: Result count ({len(results)}) mismatch with GT count ({len(gt)})")
    
    analysis = []
    for i in range(min(len(results), len(gt))):
        res_row = results.iloc[i]
        gt_row = gt.iloc[i]
        
        # Clean scores for comparison
        try:
            pred_score = float(str(res_row['top1_score']).replace(',', ''))
        except:
            pred_score = -1
            
        actual_score = float(gt_row['Ground Truth Score'])
        
        if pred_score != actual_score:
            analysis.append({
                "Query": res_row['query'],
                "Predicted Name": res_row['top1_name'],
                "Actual Name": gt_row['Ground Truth Name'],
                "Pred Score": pred_score,
                "Actual Score": actual_score,
                "Diff": abs(pred_score - actual_score),
                "Comment": res_row.get('comment', 'N/A')
            })
            
    df_fail = pd.DataFrame(analysis)
    print(f"\n--- {method_name.upper()} FAILURE ANALYSIS ---")
    if not df_fail.empty:
        print(df_fail.to_string(index=False))
    else:
        print("No failures found!")

cpu_gt = "score_extraction_benchmarks/test_data/cpus_ground_truth.csv"
gpu_gt = "score_extraction_benchmarks/test_data/gpus_ground_truth.csv"

analyze_failures("api_llm", "api_llm", cpu_gt, gpu_gt)
analyze_failures("local_llm", "local_llm", cpu_gt, gpu_gt)
