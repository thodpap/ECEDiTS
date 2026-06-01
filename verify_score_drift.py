import pandas as pd
import os

def verify_score_drift():
    base_dir = "score_extraction_benchmarks"
    cpu_db_path = os.path.join(base_dir, "benchmarks_source/passmark/cpu_benchmark_list.csv")
    gpu_db_d_path = os.path.join(base_dir, "benchmarks_source/nanoreview/desktop_gpu_nanoreview.csv")
    gpu_db_l_path = os.path.join(base_dir, "benchmarks_source/nanoreview/laptop_gpu_nanoreview.csv")
    
    cpu_gt_path = os.path.join(base_dir, "test_data/cpus_ground_truth.csv")
    gpu_gt_path = os.path.join(base_dir, "test_data/gpus_ground_truth.csv")

    cpu_db = pd.read_csv(cpu_db_path)
    gpu_db_d = pd.read_csv(gpu_db_d_path)
    gpu_db_l = pd.read_csv(gpu_db_l_path)
    gpu_db = pd.concat([gpu_db_d, gpu_db_l]).drop_duplicates(subset='gpu_name')

    cpu_gt = pd.read_csv(cpu_gt_path)
    gpu_gt = pd.read_csv(gpu_gt_path)

    print("--- CPU Score Drift Analysis ---")
    drift_count = 0
    for _, row in cpu_gt.iterrows():
        name = row['Ground Truth Name']
        gt_score = float(row['Ground Truth Score'])
        db_match = cpu_db[cpu_db['CPU Name'] == name]
        if not db_match.empty:
            db_score = float(db_match.iloc[0]['CPU Mark'])
            if db_score != gt_score:
                print(f"Drift: {name[:30]:<30} | DB: {db_score:<10} | GT: {gt_score:<10} | Diff: {abs(db_score-gt_score)}")
                drift_count += 1
    print(f"Total CPU Drifted Entries: {drift_count} / {len(cpu_gt)}")

    print("\n--- GPU Score Drift Analysis ---")
    drift_count = 0
    for _, row in gpu_gt.iterrows():
        name = row['Ground Truth Name']
        gt_score = float(row['Ground Truth Score'])
        db_match = gpu_db[gpu_db['gpu_name'] == name]
        if not db_match.empty:
            db_score = float(db_match.iloc[0]['geekbench_opencl'])
            if db_score != gt_score:
                print(f"Drift: {name[:30]:<30} | DB: {db_score:<10} | GT: {gt_score:<10} | Diff: {abs(db_score-gt_score)}")
                drift_count += 1
    print(f"Total GPU Drifted Entries: {drift_count} / {len(gpu_gt)}")

if __name__ == "__main__":
    verify_score_drift()
