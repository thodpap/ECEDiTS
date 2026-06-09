import csv
import os
import time
import json
import re
import sys
from ollama import chat

# Assuming local_llm code is available or we re-implement the filter logic
try:
    from .cpu.cpu_terminal_passmark import filter_cpus, normalize_cpu_name_with_llm
    from .gpu.gpu_terminal_nanoreview import normalize_gpu_name_with_llm, filter_gpus
except ImportError:
    from cpu.cpu_terminal_passmark import filter_cpus, normalize_cpu_name_with_llm
    from gpu.gpu_terminal_nanoreview import normalize_gpu_name_with_llm, filter_gpus

def load_csv(path):
    data = []
    if not os.path.exists(path):
        return []
    with open(path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            data.append(row)
    return data

def benchmark_local_llm(test_file, csv_path, hardware_type, name_col, score_col):
    candidates = load_csv(csv_path)
    results = []
    with open(test_file, 'r') as f:
        queries = [line.strip() for line in f if line.strip()]

    model_name = os.getenv("OLLAMA_MODEL", "nikosvolos2003/hardware-extractor-tuned-ministral:latest")

    for q in queries:
        start = time.time()
        
        # Step 1: Normalize with LLM
        try:
            if hardware_type == 'cpu':
                normalized_query = normalize_cpu_name_with_llm(q)
            else:
                normalized_query = normalize_gpu_name_with_llm(q)
        except Exception as e:
            print(f"Error normalizing {q}: {e}", file=sys.stderr)
            normalized_query = q
        
        # Step 2: Filter with smart logic
        if hardware_type == 'cpu':
            filtered = filter_cpus(candidates, normalized_query)
        else:
            filtered = filter_gpus(candidates, normalized_query)
        
        # Step 3: Pick best with LLM
        if filtered:
            filtered_csv = f"{name_col},{score_col}\n"
            for item in filtered[:15]:
                filtered_csv += f"{item[name_col]},{item[score_col]}\n"
            
            prompt_score = f"Pick the best match for '{q}' from this list and return its score:\n{filtered_csv}\nReturn ONLY JSON: {{\"comment\": \"<brief thinking process>\", \"score\": <number>, \"name\": \"<canonical name>\"}}"
            comment = ""
            try:
                response = chat(
                    model=model_name, 
                    messages=[{'role': 'user', 'content': prompt_score}],
                    options={'temperature': 0.0}
                )
                # Extract JSON
                match = re.search(r'\{.*\}', response.message.content, re.DOTALL)
                if match:
                    parsed = json.loads(match.group())
                    picked_name = str(parsed.get('name', '')).strip().lower()
                    
                    # Validation: Search for picked_name in filtered list
                    best_match = None
                    for item in filtered[:15]:
                        cand_name = str(item[name_col]).lower()
                        if picked_name == cand_name or picked_name in cand_name or cand_name in picked_name:
                            best_match = item
                            break
                    
                    if best_match:
                        top1_name = best_match[name_col]
                        top1_score = best_match[score_col]
                        comment = parsed.get('comment', "")
                    else:
                        top1_name = parsed.get('name', filtered[0][name_col])
                        top1_score = parsed.get('score', filtered[0][score_col])
                        comment = parsed.get('comment', "") + " (Unvalidated match)"
                else:
                    top1_name = filtered[0][name_col]
                    top1_score = filtered[0][score_col]
            except:
                top1_name = filtered[0][name_col]
                top1_score = filtered[0][score_col]
        else:
            top1_name = "N/A"
            top1_score = -1
            comment = "No candidates found"
            
        latency = (time.time() - start) * 1000
        top3_names = [c[name_col] for c in filtered[:3]] if filtered else []
        
        results.append({
            "query": q,
            "top1_name": top1_name,
            "top1_score": top1_score,
            "comment": comment,
            "top3_names": top3_names,
            "latency": latency
        })
        
        print(f"[{hardware_type.upper()}] Query: '{q}' -> Selected: '{top1_name}' ({top1_score}) | Latency: {latency:.1f}ms | Comment: {comment}")
        sys.stdout.flush()
    return results

if __name__ == "__main__":
    pass
