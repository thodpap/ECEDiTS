import csv
import os
import re
import json
import time
import pandas as pd
import google.generativeai as genai
from google.api_core import retry

# Configure Gemini
API_KEY = "AIzaSyBCbHbEwSEALu9eoKYWlrLk59_szlHorms"
genai.configure(api_key=API_KEY)
MODEL_NAME = "models/gemini-1.5-flash"

def load_db(path):
    return pd.read_csv(path)

@retry.Retry(predicate=retry.if_exception_type(Exception))
def call_gemini(prompt):
    model = genai.GenerativeModel(model_name=MODEL_NAME)
    response = model.generate_content(prompt, generation_config=genai.types.GenerationConfig(temperature=0.0))
    return response.text

def formalize_batch(queries, db_df, hardware_type, name_col):
    db_names = db_df[name_col].tolist()
    
    # We provide a condensed list of candidates for each query to save tokens/context
    prompt = f"You are a hardware expert. I have a list of messy/informal {hardware_type} query strings. Some are just numbers.\n"
    prompt += "Your task:\n1. Create a 'Formal Query' (recognizable, branded name).\n2. Identify the exact 'Canonical Name' from my database for that hardware.\n\n"
    prompt += "Output ONLY valid JSON in format: [{\"original\": \"...\", \"formal\": \"...\", \"canonical\": \"...\"}, ...]\n\n"
    
    for q in queries:
        # Heuristic to find likely candidates to include in prompt
        tokens = str(q).lower().split()
        if not tokens: continue
        key = tokens[0] if len(tokens[0]) > 2 else (tokens[1] if len(tokens) > 1 else tokens[0])
        candidates = [n for n in db_names if key in str(n).lower()]
        candidates = candidates[:30] # Keep prompt lean
        
        prompt += f"Messy: '{q}'\nCandidates in DB: {candidates}\n---\n"

    try:
        resp = call_gemini(prompt)
        match = re.search(r'\[.*\]', resp, re.DOTALL)
        if match:
            return json.loads(match.group())
    except Exception as e:
        print(f"Error in batch: {e}")
    return []

def main():
    base = "score_extraction_benchmarks"
    test_dir = os.path.join(base, "test_data")
    
    # Load Databases for mapping
    cpu_db = load_db(os.path.join(base, "benchmarks_source/passmark/cpu_benchmark_list.csv"))
    gpu_db = load_db(os.path.join(base, "benchmarks_source/nanoreview/combined_gpu_benchmarks.csv"))
    
    targets = [
        ('cpus.txt', cpu_db, 'cpu', 'CPU Name', 'CPU Mark', 'cpus_ground_truth.csv'),
        ('gpus.txt', gpu_db, 'gpu', 'gpu_name', 'geekbench_opencl', 'gpus_ground_truth.csv')
    ]
    
    for test_file, db_df, h_type, name_col, score_col, gt_file in targets:
        with open(os.path.join(test_dir, test_file), 'r') as f:
            queries = [line.strip() for line in f if line.strip()]
            
        print(f"Processing {len(queries)} {h_type} entries...")
        results = []
        # Batches of 10
        for i in range(0, len(queries), 10):
            batch = queries[i:i+10]
            refined = formalize_batch(batch, db_df, h_type, name_col)
            results.extend(refined)
            time.sleep(1) # Slow down for quota
            
        # Update files
        formal_queries = []
        gt_rows = []
        
        # Build lookup map for scores
        score_map = dict(zip(db_df[name_col], db_df[score_col]))
        
        for res in results:
            formal_queries.append(res['formal'])
            can_name = res['canonical']
            score = score_map.get(can_name, -1)
            gt_rows.append([res['formal'], can_name, score])
            
        # Overwrite text file
        with open(os.path.join(test_dir, test_file), 'w') as f:
            for q in formal_queries:
                f.write(f"{q}\n")
                
        # Overwrite GT CSV
        with open(os.path.join(test_dir, gt_file), 'w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(["User Input", "Ground Truth Name", "Ground Truth Score"])
            writer.writerows(gt_rows)
            
        print(f"✅ Updated {test_file} and {gt_file}")

if __name__ == "__main__":
    main()
