import pandas as pd
import os
import random
import re

def extreme_commoner(name, i):
    # The goal is to be as tough as possible while still being 'typical'
    q = str(name).lower()
    
    # 1. Total Brand/Series Removal (The 'Lazy User')
    q = q.replace("nvidia ", "").replace("geforce ", "").replace("intel core ", "").replace("amd ryzen ", "").replace("apple ", "").replace("radeon ", "").replace("intel ", "").replace("amd ", "")
    
    # 2. Fragmented Naming (Users often omit 'RTX', 'RX', or 'i9')
    if i % 2 == 0:
        q = q.replace("rtx ", "").replace("rx ", "").replace("i9 ", "").replace("i7 ", "").replace("i5 ", "").replace("i3 ", "")
    
    # 3. Slang/Lazy Suffixes
    q = q.replace("laptop", "lptp").replace("mobile", "mob").replace("edition", "").replace("graphics", "gpu")
    
    # 4. Realistic Character Noise (Fat fingers / Slang)
    # 30% chance for a 'typical' typo
    if i % 3 == 0 and len(q) > 4:
        r = random.random()
        if r < 0.33:
            # Omit a vowel
            q = re.sub(r'[aeiou]', '', q, count=1)
        elif r < 0.66:
            # Double a letter
            idx = random.randint(0, len(q)-1)
            q = q[:idx] + q[idx] + q[idx:]
        else:
            # Swap adjacent
            idx = random.randint(0, len(q)-2)
            q_list = list(q)
            q_list[idx], q_list[idx+1] = q_list[idx+1], q_list[idx]
            q = "".join(q_list)
            
    # 5. Spacing Chaos
    if i % 4 == 0:
        q = q.replace(" ", "").replace("-", "") # squished
    elif i % 4 == 1:
        q = q.replace("-", " ") # space instead of dash
        
    return q.strip()

def normalize_names():
    random.seed(1337) # For consistency
    # Resolve base_dir to the parent directory of this utils folder
    base_dir = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    
    # CPU now uses PassMark
    cpu_csv = os.path.join(base_dir, "benchmarks_source/passmark/cpu_benchmark_list.csv")
    gpu_csv = os.path.join(base_dir, "benchmarks_source/nanoreview/combined_gpu_benchmarks.csv")
    
    cpu_df = pd.read_csv(cpu_csv)
    gpu_df = pd.read_csv(gpu_csv)
    
    # Scale to 200 CPUs and 250 GPUs
    # We sort by score to get the most "famous" ones at the top
    cpu_df = cpu_df.sort_values(by='CPU Mark', ascending=False)
    gpu_df = gpu_df.sort_values(by='geekbench_opencl', ascending=False)
    
    top_cpus = cpu_df.head(150).copy()
    top_gpus = gpu_df.head(150).copy()
    
    cpu_queries = []
    cpu_gt = []
    
    for i, (idx, row) in enumerate(top_cpus.iterrows()):
        name = row['CPU Name']
        score = row['CPU Mark']
        query = extreme_commoner(name, i)
        cpu_queries.append(query)
        cpu_gt.append({"User Input": query, "Ground Truth Name": name, "Ground Truth Score": score})
        
    gpu_queries = []
    gpu_gt = []
    
    for i, (idx, row) in enumerate(top_gpus.iterrows()):
        name = row['gpu_name']
        score = row['geekbench_opencl']
        query = extreme_commoner(name, i)
        gpu_queries.append(query)
        gpu_gt.append({"User Input": query, "Ground Truth Name": name, "Ground Truth Score": score})

    # Save
    with open(os.path.join(base_dir, "test_data/cpus.txt"), 'w') as f:
        f.write("\n".join(cpu_queries))
    with open(os.path.join(base_dir, "test_data/gpus.txt"), 'w') as f:
        f.write("\n".join(gpu_queries))
        
    pd.DataFrame(cpu_gt).to_csv(os.path.join(base_dir, "test_data/cpus_ground_truth.csv"), index=False)
    pd.DataFrame(gpu_gt).to_csv(os.path.join(base_dir, "test_data/gpus_ground_truth.csv"), index=False)
    
    print(f"🔥 Created MASSIVE EXTREME test set using PASSMARK for CPUs ({len(cpu_gt)} CPUs and {len(gpu_gt)} GPUs).")

if __name__ == "__main__":
    normalize_names()
