import csv
import os
import time
from rapidfuzz import process, fuzz

def load_csv(path, name_col):
    data = []
    if not os.path.exists(path):
        return []
    with open(path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            data.append(row)
    return data

def benchmark_fuzzy(test_file, csv_path, name_col, score_col):
    candidates = load_csv(csv_path, name_col)
    candidate_names = [c[name_col] for c in candidates]
    
    results = []
    with open(test_file, 'r') as f:
        queries = [line.strip() for line in f if line.strip()]
    
    for q in queries:
        start = time.time()
        # Using token_sort_ratio for better robustness to word order
        matches = process.extract(q, candidate_names, scorer=fuzz.token_sort_ratio, limit=3)
        latency = (time.time() - start) * 1000
        
        top1_name = matches[0][0] if matches else "N/A"
        # Find the candidate record for the top name
        top1_record = next((c for c in candidates if c[name_col] == top1_name), None)
        top1_score = top1_record[score_col] if top1_record else -1
        
        top3_names = [m[0] for m in matches]
        
        results.append({
            "query": q,
            "top1_name": top1_name,
            "top1_score": top1_score,
            "comment": "Fuzzy matched using token_sort_ratio",
            "top3_names": top3_names,
            "latency": latency
        })
    return results

if __name__ == "__main__":
    pass
