import pandas as pd
import os

def analyze_discrepancies():
    base_dir = "score_extraction_benchmarks"
    api_results_path = os.path.join(base_dir, "api_llm/api_llm_results.csv")
    cpu_gt_path = os.path.join(base_dir, "test_data/cpus_ground_truth.csv")
    gpu_gt_path = os.path.join(base_dir, "test_data/gpus_ground_truth.csv")

    if not os.path.exists(api_results_path):
        print(f"Error: {api_results_path} not found.")
        return

    api_df = pd.read_csv(api_results_path)
    cpu_gt = pd.read_csv(cpu_gt_path)
    gpu_gt = pd.read_csv(gpu_gt_path)
    
    gt_df = pd.concat([cpu_gt, gpu_gt])
    gt_map = {row['User Input']: row for _, row in gt_df.iterrows()}
    
    mismatches = []
    total_checked = 0
    name_matches = 0
    score_matches = 0
    
    for _, res in api_df.iterrows():
        q = res['query']
        if q not in gt_map:
            continue
            
        total_checked += 1
        gt_row = gt_map[q]
        actual_name = gt_row['Ground Truth Name']
        actual_score = float(gt_row['Ground Truth Score'])
        
        pred_name = res['top1_name']
        try:
            val = str(res['top1_score']).replace(',', '')
            pred_score = float(val) if val and val != 'nan' and val != '-1' else 0
        except:
            pred_score = 0
            
        name_match = (pred_name == actual_name)
        score_match = (pred_score == actual_score)
        
        if name_match: name_matches += 1
        if score_match: score_matches += 1
        
        if not score_match:
            mismatches.append({
                "Query": q,
                "Name Match": name_match,
                "Pred Name": pred_name,
                "GT Name": actual_name,
                "Pred Score": pred_score,
                "GT Score": actual_score
            })

    print(f"Total Checked: {total_checked}")
    print(f"Name Match Rate: {name_matches/total_checked:.2%}")
    print(f"Score Match Rate: {score_matches/total_checked:.2%}")
    print("\nDetailed Mismatches (Name Match but Score Mismatch):")
    print(f"{'Query':<25} | {'Pred Score':<10} | {'GT Score':<10} | {'Diff':<10}")
    print("-" * 60)
    for m in mismatches:
        if m["Name Match"]:
            diff = abs(m["Pred Score"] - m["GT Score"])
            print(f"{m['Query'][:25]:<25} | {m['Pred Score']:<10} | {m['GT Score']:<10} | {diff:<10}")

    print("\nMismatches where Name also failed:")
    for m in mismatches:
        if not m["Name Match"]:
            print(f"Query: {m['Query']}")
            print(f"  Pred: {m['Pred Name']} (Score: {m['Pred Score']})")
            print(f"  GT  : {m['GT Name']} (Score: {m['GT Score']})")

if __name__ == "__main__":
    analyze_discrepancies()
