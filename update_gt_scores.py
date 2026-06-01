import pandas as pd
import os

def update_gt_scores():
    base_dir = "score_extraction_benchmarks"
    cpu_db_path = os.path.join(base_dir, "benchmarks_source/passmark/cpu_benchmark_list.csv")
    gpu_db_d_path = os.path.join(base_dir, "benchmarks_source/nanoreview/desktop_gpu_nanoreview.csv")
    gpu_db_l_path = os.path.join(base_dir, "benchmarks_source/nanoreview/laptop_gpu_nanoreview.csv")
    
    cpu_gt_path = os.path.join(base_dir, "test_data/cpus_ground_truth.csv")
    gpu_gt_path = os.path.join(base_dir, "test_data/gpus_ground_truth.csv")

    # Load databases
    cpu_db = pd.read_csv(cpu_db_path)
    gpu_db_d = pd.read_csv(gpu_db_d_path)
    gpu_db_l = pd.read_csv(gpu_db_l_path)
    gpu_db = pd.concat([gpu_db_d, gpu_db_l]).drop_duplicates(subset='gpu_name')

    # Update CPU GT
    cpu_gt = pd.read_csv(cpu_gt_path)
    updated_cpus = 0
    for idx, row in cpu_gt.iterrows():
        name = row['Ground Truth Name']
        db_match = cpu_db[cpu_db['CPU Name'] == name]
        if not db_match.empty:
            new_score = db_match.iloc[0]['CPU Mark']
            if float(row['Ground Truth Score']) != float(new_score):
                cpu_gt.at[idx, 'Ground Truth Score'] = new_score
                updated_cpus += 1
    cpu_gt.to_csv(cpu_gt_path, index=False)
    print(f"✅ Updated {updated_cpus} CPU Ground Truth scores.")

    # Update GPU GT
    gpu_gt = pd.read_csv(gpu_gt_path)
    updated_gpus = 0
    for idx, row in gpu_gt.iterrows():
        name = row['Ground Truth Name']
        db_match = gpu_db[gpu_db['gpu_name'] == name]
        if not db_match.empty:
            new_score = db_match.iloc[0]['geekbench_opencl']
            if float(row['Ground Truth Score']) != float(new_score):
                gpu_gt.at[idx, 'Ground Truth Score'] = new_score
                updated_gpus += 1
    gpu_gt.to_csv(gpu_gt_path, index=False)
    print(f"✅ Updated {updated_gpus} GPU Ground Truth scores.")

if __name__ == "__main__":
    update_gt_scores()
