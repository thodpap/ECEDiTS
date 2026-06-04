import csv
import os
import re
from rapidfuzz import process, fuzz

def load_db(path, name_col):
    data = {}
    if not os.path.exists(path):
        return data
    with open(path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            data[row[name_col]] = row
    return data

def find_best_match(query, db_names):
    # Try exact match first (case-insensitive)
    for name in db_names:
        if query.lower() == name.lower():
            return name
            
    # Try to see if query is a substantial part of the name
    matches = []
    for name in db_names:
        if query.lower() in name.lower():
            matches.append(name)
    
    if matches:
        # Pick the shortest match that contains the query (usually the base model)
        return min(matches, key=len)
        
    # Fallback to fuzzy matching
    best = process.extractOne(query, db_names, scorer=fuzz.token_sort_ratio)
    return best[0] if best else None

def generate_gt(test_file, db_path, name_col, score_col, output_path):
    db = load_db(db_path, name_col)
    db_names = list(db.keys())
    
    with open(test_file, 'r') as f:
        queries = [line.strip() for line in f if line.strip()]
        
    gt_data = []
    for q in queries:
        best_name = find_best_match(q, db_names)
        if best_name:
            score = db[best_name][score_col]
            gt_data.append([q, best_name, score])
        else:
            print(f"No match for {q}")
            
    with open(output_path, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(["User Input", "Ground Truth Name", "Ground Truth Score"])
        writer.writerows(gt_data)
    print(f"Generated {output_path}")

# Paths
base = "score_extraction_benchmarks"
cpu_db_path = os.path.join(base, "benchmarks_source/nanoreview/desktop_cpu_nanoreview.csv")
gpu_db_d = os.path.join(base, "benchmarks_source/nanoreview/desktop_gpu_nanoreview.csv")
gpu_db_l = os.path.join(base, "benchmarks_source/nanoreview/laptop_gpu_nanoreview.csv")

# Merge GPU DBs for matching
gpu_db = {}
for path in [gpu_db_d, gpu_db_l]:
    if not os.path.exists(path): continue
    with open(path, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            gpu_db[row['gpu_name']] = row
            
# Save combined GPU DB for generating GT
combined_gpu_path = "temp_gpu_db.csv"
with open(combined_gpu_path, 'w', newline='') as f:
    writer = csv.DictWriter(f, fieldnames=['gpu_name', 'geekbench_opencl'])
    writer.writeheader()
    for name, row in gpu_db.items():
        writer.writerow({'gpu_name': name, 'geekbench_opencl': row['geekbench_opencl']})

# CPUs now use Nanoreview (multi_core score as the primary benchmark)
generate_gt(os.path.join(base, "test_data/cpus.txt"), cpu_db_path, "cpu_name", "multi_core", os.path.join(base, "test_data/cpus_ground_truth.csv"))
generate_gt(os.path.join(base, "test_data/gpus.txt"), combined_gpu_path, "gpu_name", "geekbench_opencl", os.path.join(base, "test_data/gpus_ground_truth.csv"))
