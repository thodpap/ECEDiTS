import pandas as pd
import os
import random

def main():
    base_dir = "/home/nikosthedev/Desktop/ECEDiTS/score_extraction_benchmarks"
    test_data_dir = os.path.join(base_dir, "test_data")
    
    cpu_gt_path = os.path.join(test_data_dir, "cpus_ground_truth.csv")
    gpu_gt_path = os.path.join(test_data_dir, "gpus_ground_truth.csv")
    
    # 1. Load existing ground truths
    cpu_gt = pd.read_csv(cpu_gt_path)
    gpu_gt = pd.read_csv(gpu_gt_path)
    
    current_cpu_count = len(cpu_gt)
    current_gpu_count = len(gpu_gt)
    
    print(f"Current CPU count: {current_cpu_count}")
    print(f"Current GPU count: {current_gpu_count}")
    
    # 2. Expand CPUs if needed
    if current_cpu_count < 200:
        cpus_needed = 200 - current_cpu_count
        print(f"Sampling {cpus_needed} new CPUs...")
        
        cpu_db_path = os.path.join(base_dir, "benchmarks_source/passmark/cpu_benchmark_list.csv")
        cpu_db = pd.read_csv(cpu_db_path)
        
        # Filter out existing CPUs
        existing_cpu_names = set(cpu_gt['Ground Truth Name'].str.lower())
        available_cpus = cpu_db[~cpu_db['CPU Name'].str.lower().isin(existing_cpu_names)]
        
        if len(available_cpus) < cpus_needed:
            raise ValueError(f"Not enough CPUs in database to sample. Available: {len(available_cpus)}")
            
        sampled_cpus = available_cpus.sample(n=cpus_needed, random_state=42)
        
        new_cpu_rows = []
        for _, row in sampled_cpus.iterrows():
            new_cpu_rows.append({
                'User Input': row['CPU Name'], # Placeholder, mess_up_dataset.py will overwrite this
                'Ground Truth Name': row['CPU Name'],
                'Ground Truth Score': int(row['CPU Mark'])
            })
            
        new_cpu_df = pd.DataFrame(new_cpu_rows)
        cpu_gt = pd.concat([cpu_gt, new_cpu_df], ignore_index=True)
        cpu_gt.to_csv(cpu_gt_path, index=False)
        print("CPUs expanded successfully.")
        
    # 3. Expand GPUs if needed
    if current_gpu_count < 200:
        gpus_needed = 200 - current_gpu_count
        print(f"Sampling {gpus_needed} new GPUs...")
        
        gpu_db_path = os.path.join(base_dir, "benchmarks_source/nanoreview/combined_gpu_benchmarks.csv")
        gpu_db = pd.read_csv(gpu_db_path)
        
        # Filter out existing GPUs
        existing_gpu_names = set(gpu_gt['Ground Truth Name'].str.lower())
        available_gpus = gpu_db[~gpu_db['gpu_name'].str.lower().isin(existing_gpu_names)]
        
        if len(available_gpus) < gpus_needed:
            raise ValueError(f"Not enough GPUs in database to sample. Available: {len(available_gpus)}")
            
        sampled_gpus = available_gpus.sample(n=gpus_needed, random_state=42)
        
        new_gpu_rows = []
        for _, row in sampled_gpus.iterrows():
            new_gpu_rows.append({
                'User Input': row['gpu_name'], # Placeholder, mess_up_dataset.py will overwrite this
                'Ground Truth Name': row['gpu_name'],
                'Ground Truth Score': int(row['geekbench_opencl'])
            })
            
        new_gpu_df = pd.DataFrame(new_gpu_rows)
        gpu_gt = pd.concat([gpu_gt, new_gpu_df], ignore_index=True)
        gpu_gt.to_csv(gpu_gt_path, index=False)
        print("GPUs expanded successfully.")

    print(f"Final CPU count: {len(cpu_gt)}")
    print(f"Final GPU count: {len(gpu_gt)}")

if __name__ == "__main__":
    main()
