import csv
import os
import time
import requests
import json
import re

OLLAMA_API_URL = "http://127.0.0.1:11434/api/generate"

def query_qwen_to_mutate(name, hardware_type):
    prompt = f"""You are a search query parser for a hardware database.
Your task is to rewrite the hardware name '{name}' into a search query exactly as a typical non-technical user would type it in a search bar.
RULES:
1. Make it look like a real, imperfect user query.
2. Use common abbreviations, drop official prefixes (like dropping 'Intel Core', 'AMD Ryzen', 'NVIDIA GeForce', 'Radeon'), or write them in lowercase/shorthand.
3. You can introduce slight common spelling typos (e.g., 'ryzen' -> 'ryzn' or 'rayzen', 'core' -> 'cor', 'geforce' -> 'geforc', 'nvidia' -> 'nvdia').
4. You can add casual terms like 'cpu', 'gpu', 'card', 'chip' (e.g., 'i5 12400 cpu', 'rtx 3060 card').
5. Keep it short (1 to 4 words), just like a real search query.
6. Output ONLY the mutated query. No quotes, no formatting, no comments, no explanation.

EXAMPLES:
- Input: 'Intel Core i9 14900K' -> Output: 'i9 14900k'
- Input: 'AMD Ryzen 7 7800X3D' -> Output: 'ryzen 7800x3d cpu'
- Input: 'NVIDIA GeForce RTX 4090' -> Output: 'rtx 4090 card'
- Input: 'Apple M3 Max' -> Output: 'm3 max chip'

Input: '{name}'
Output:"""

    payload = {
        "model": "qwen2.5:7b",
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.4
        }
    }
    
    try:
        resp = requests.post(OLLAMA_API_URL, json=payload, timeout=60)
        resp.raise_for_status()
        mutated = resp.json()["response"].strip()
        mutated = re.sub(r'^["\'`]+|["\'`]+$', '', mutated)
        return mutated
    except Exception as e:
        print(f"Failed to query Ollama for {name}: {e}")
        return name.lower()

def generate_realistic_dataset(gt_path, txt_path, hardware_type):
    rows = []
    with open(gt_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
            
    new_rows = []
    queries = []
    
    print(f"🧬 Mutating {len(rows)} {hardware_type} entries into realistic user queries...")
    
    for i, row in enumerate(rows):
        canonical_name = row['Ground Truth Name']
        mutated_query = query_qwen_to_mutate(canonical_name, hardware_type)
        
        row['User Input'] = mutated_query
        new_rows.append(row)
        queries.append(mutated_query)
        if (i+1) % 10 == 0:
            print(f"  Processed {i+1}/{len(rows)}...")
        
    with open(gt_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['User Input', 'Ground Truth Name', 'Ground Truth Score'])
        writer.writeheader()
        writer.writerows(new_rows)
        
    with open(txt_path, 'w', encoding='utf-8') as f:
        for q in queries:
            f.write(q + "\n")
            
    print(f"✅ Generated {len(queries)} realistic user queries in {txt_path} and synced ground truth at {gt_path}")

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    cpu_gt = os.path.join(base_dir, "cpus_ground_truth.csv")
    cpu_txt = os.path.join(base_dir, "cpus.txt")
    gpu_gt = os.path.join(base_dir, "gpus_ground_truth.csv")
    gpu_txt = os.path.join(base_dir, "gpus.txt")
    
    generate_realistic_dataset(cpu_gt, cpu_txt, "cpu")
    generate_realistic_dataset(gpu_gt, gpu_txt, "gpu")

if __name__ == "__main__":
    main()
