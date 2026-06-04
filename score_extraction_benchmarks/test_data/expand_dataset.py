import pandas as pd
import random
import os
import re

def messy_name(name):
    # Common user patterns:
    # 1. Lowercase everything
    # 2. Remove "Intel Core" or "AMD"
    # 3. Add typos (swap chars, skip chars)
    # 4. Remove dashes or spaces
    
    clean = name.lower()
    clean = clean.replace('intel core ', '').replace('amd ', '').replace('nvidia ', '').replace('radeon ', '')
    clean = clean.replace(' @ ', ' ').replace('ghz', '').strip()
    
    # Randomly remove dashes/spaces
    if random.random() > 0.5:
        clean = clean.replace('-', ' ')
    if random.random() > 0.5:
        clean = clean.replace(' ', '')
        
    # Inject a typo in ~30% of names
    if random.random() < 0.3 and len(clean) > 4:
        idx = random.randint(1, len(clean)-2)
        typo_type = random.choice(['swap', 'skip', 'extra'])
        if typo_type == 'swap':
            clean = clean[:idx] + clean[idx+1] + clean[idx] + clean[idx+2:]
        elif typo_type == 'skip':
            clean = clean[:idx] + clean[idx+1:]
        else:
            clean = clean[:idx] + random.choice('xyz123') + clean[idx:]
            
    return clean

def expand_dataset():
    base_dir = "score_extraction_benchmarks"
    cpu_db = pd.read_csv(os.path.join(base_dir, "benchmarks_source/nanoreview/desktop_cpu_nanoreview.csv"))
    gpu_db = pd.read_csv(os.path.join(base_dir, "benchmarks_source/nanoreview/combined_gpu_benchmarks.csv"))
    
    cpu_gt = pd.read_csv(os.path.join(base_dir, "test_data/cpus_ground_truth.csv"))
    gpu_gt = pd.read_csv(os.path.join(base_dir, "test_data/gpus_ground_truth.csv"))
    
    existing_cpus = set(cpu_gt['Ground Truth Name'].tolist())
    existing_gpus = set(gpu_gt['Ground Truth Name'].tolist())
    
    # Pick 40 new CPUs
    new_cpus = []
    candidates = cpu_db[~cpu_db['cpu_name'].isin(existing_cpus)].sample(n=100) # Sample more to ensure variety
    for _, row in candidates.iterrows():
        if len(new_cpus) >= 40: break
        name = row['cpu_name']
        score = row['multi_core']
        new_cpus.append({'User Input': messy_name(name), 'Ground Truth Name': name, 'Ground Truth Score': score})
        
    # Pick 40 new GPUs
    new_gpus = []
    candidates = gpu_db[~gpu_db['gpu_name'].isin(existing_gpus)].sample(n=100)
    for _, row in candidates.iterrows():
        if len(new_gpus) >= 40: break
        name = row['gpu_name']
        score = row['geekbench_opencl']
        new_gpus.append({'User Input': messy_name(name), 'Ground Truth Name': name, 'Ground Truth Score': score})
        
    # Append to files
    new_cpu_df = pd.DataFrame(new_cpus)
    new_gpu_df = pd.DataFrame(new_gpus)
    
    new_cpu_df.to_csv(os.path.join(base_dir, "test_data/cpus_ground_truth.csv"), mode='a', header=False, index=False)
    new_gpu_df.to_csv(os.path.join(base_dir, "test_data/gpus_ground_truth.csv"), mode='a', header=False, index=False)
    
    # Also update the .txt files
    with open(os.path.join(base_dir, "test_data/cpus.txt"), 'a') as f:
        for inp in new_cpu_df['User Input']:
            f.write(f"\n{inp}")
            
    with open(os.path.join(base_dir, "test_data/gpus.txt"), 'a') as f:
        for inp in new_gpu_df['User Input']:
            f.write(f"\n{inp}")
            
    print(f"✅ Added {len(new_cpus)} CPUs and {len(new_gpus)} GPUs with messy names.")
    print("Sample CPU messy names:", new_cpu_df['User Input'].head(5).tolist())
    print("Sample GPU messy names:", new_gpu_df['User Input'].head(5).tolist())

if __name__ == "__main__":
    expand_dataset()
