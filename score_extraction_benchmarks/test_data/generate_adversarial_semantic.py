import csv
import os
import time
import requests
import json
import re

OLLAMA_API_URL = "http://127.0.0.1:11434/api/generate"

def query_qwen_to_mutate(name, hardware_type):
    prompt = f"""You are a hardware specialist.
Your task is to rewrite the hardware name '{name}' into a natural description, synonym, or procurement request.
RULES:
1. Do NOT include the exact alphanumeric model number or suffix from the name (e.g., if the name has '14900K', do NOT output '14900K', '14900', or '14900KS'; if it has '4090', do NOT output '4090').
2. Describe the hardware using its brand, generation, release year, architecture, performance tier, or core/memory specifications.
3. Keep it realistic (e.g., like a customer request, procurement ticket, or technician log).
4. Output ONLY the rewritten phrase. No markdown, no quotes, no conversational filler, and no explanation.

EXAMPLES:
- Input: 'Intel Core i9 14900K' -> Output: 'Intel flagship fourteenth generation i9 desktop processor'
- Input: 'AMD Ryzen 7 7800X3D' -> Output: 'AMD Zen 4 eight core processor with 3D V-Cache'
- Input: 'NVIDIA GeForce RTX 4090' -> Output: 'Nvidias top tier Ada Lovelace desktop graphics card'
- Input: 'Apple M3 Max' -> Output: 'Apples high end M3 system on a chip for MacBook Pro'

Input: '{name}'
Output:"""

    payload = {
        "model": "qwen2.5:7b",
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2
        }
    }
    
    try:
        resp = requests.post(OLLAMA_API_URL, json=payload, timeout=60)
        resp.raise_for_status()
        mutated = resp.json()["response"].strip()
        # Clean any surrounding quotes or markdown
        mutated = re.sub(r'^["\'`]+|["\'`]+$', '', mutated)
        return mutated
    except Exception as e:
        print(f"Failed to query Ollama for {name}: {e}")
        # Fallback mutation if API fails
        return f"high performance {hardware_type} similar to {name}"

def generate_adversarial_dataset(gt_path, txt_path, hardware_type):
    rows = []
    with open(gt_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
            
    new_rows = []
    queries = []
    
    print(f"🧬 Mutating {len(rows)} {hardware_type} entries via local Qwen-2.5:7b...")
    
    for i, row in enumerate(rows):
        canonical_name = row['Ground Truth Name']
        mutated_query = query_qwen_to_mutate(canonical_name, hardware_type)
        
        # Strip exact model numbers just in case the model failed to follow instructions perfectly
        # We find parts of the name that look like numbers/codes and check if they are in the mutated query
        parts = re.findall(r'\b\d+\w*\b', canonical_name)
        for p in parts:
            if len(p) >= 3 and p.lower() in mutated_query.lower():
                mutated_query = re.sub(rf'\b{p}\b', '[REDACTED]', mutated_query, flags=re.IGNORECASE)
        
        row['User Input'] = mutated_query
        new_rows.append(row)
        queries.append(mutated_query)
        if (i+1) % 10 == 0:
            print(f"  Processed {i+1}/{len(rows)}...")
        
    # Write back the updated ground truth CSV
    with open(gt_path, 'w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['User Input', 'Ground Truth Name', 'Ground Truth Score'])
        writer.writeheader()
        writer.writerows(new_rows)
        
    # Write back the text file list of queries
    with open(txt_path, 'w', encoding='utf-8') as f:
        for q in queries:
            f.write(q + "\n")
            
    print(f"✅ Generated {len(queries)} adversarial semantic queries in {txt_path} and synced ground truth at {gt_path}")

def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    cpu_gt = os.path.join(base_dir, "cpus_ground_truth.csv")
    cpu_txt = os.path.join(base_dir, "cpus.txt")
    gpu_gt = os.path.join(base_dir, "gpus_ground_truth.csv")
    gpu_txt = os.path.join(base_dir, "gpus.txt")
    
    generate_adversarial_dataset(cpu_gt, cpu_txt, "cpu")
    generate_adversarial_dataset(gpu_gt, gpu_txt, "gpu")

if __name__ == "__main__":
    main()
