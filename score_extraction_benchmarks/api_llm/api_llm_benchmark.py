import csv
import os
import time
import json
import re
import sys
from ollama import chat

# Reusing the smart filtering logic from local_llm
try:
    from local_llm.cpu.cpu_terminal_passmark import filter_cpus, normalize_cpu_name_with_llm
    from local_llm.gpu.gpu_terminal_nanoreview import filter_gpus, normalize_gpu_name_with_llm
except ImportError:
    import sys
    sys.path.append(os.path.join(os.path.dirname(__file__), '../local_llm'))
    from cpu.cpu_terminal_passmark import filter_cpus, normalize_cpu_name_with_llm
    from gpu.gpu_terminal_nanoreview import filter_gpus, normalize_gpu_name_with_llm

# Use ministral-3:3b via Ollama (Free and Local) to bypass 403 subscription errors
MODEL_NAME = "ministral-3:3b"

def load_csv(path):
    data = []
    if not os.path.exists(path):
        return []
    with open(path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            data.append(row)
    return data

def call_ollama_api(prompt, system_prompt=None):
    """Call Ollama API using the specified model."""
    messages = []
    if system_prompt:
        messages.append({'role': 'system', 'content': system_prompt})
    messages.append({'role': 'user', 'content': prompt})
    
    try:
        response = chat(
            model=MODEL_NAME,
            messages=messages
        )
        return response.message.content
    except Exception as e:
        print(f"Error calling Ollama ({MODEL_NAME}): {e}")
        return ""

def benchmark_api_llm(test_file, csv_path, hardware_type, name_col, score_col):
    candidates = load_csv(csv_path)
    results = []
    with open(test_file, 'r') as f:
        queries = [line.strip() for line in f if line.strip()]

    for q in queries:
        start = time.time()
        
        # Step 1: Normalize with LLM (using the same logic as local_llm but with GLM)
        # We override the model used by the imported functions by setting an env var temporarily
        # or just implementing the call here to be explicit.
        system_content_norm = f"""You are a strict {'CPU' if hardware_type == 'cpu' else 'GPU'} model name extractor.
Your ONLY job is to extract the core model identifier from the user input.
Output ONLY the core model ID."""
        prompt_norm = f"Input: '{q}'\nOutput:"
        normalized_query = call_ollama_api(prompt_norm, system_content_norm).strip()
        # Clean up possible fences or "Output:" prefix
        normalized_query = re.sub(r'^(Output:|Normalized:)\s*', '', normalized_query, flags=re.IGNORECASE)
        normalized_query = re.sub(r'^```(?:json|text)?\s*', '', normalized_query, flags=re.IGNORECASE)
        normalized_query = re.sub(r'\s*```$', '', normalized_query).strip()
        
        if not normalized_query:
            normalized_query = q
        
        # Step 2: Filter with smart logic (Identical to Local LLM)
        if hardware_type == 'cpu':
            filtered = filter_cpus(candidates, normalized_query)
        else:
            filtered = filter_gpus(candidates, normalized_query)
        
        # Step 3: Pick best with LLM
        if filtered:
            filtered_csv = f"{name_col},{score_col}\n"
            for item in filtered[:15]:
                filtered_csv += f"{item[name_col]},{item[score_col]}\n"
            
            system_content_score = "You are a hardware benchmark database matcher. Your job is to return the correct score from the provided candidate list."
            prompt_score = f"Pick the best match for '{q}' from this list and return its score:\n{filtered_csv}\nReturn ONLY JSON: {{\"comment\": \"<brief thinking process>\", \"score\": <number>, \"name\": \"<canonical name>\"}}"
            
            resp_content = call_ollama_api(prompt_score, system_content_score)
            
            comment = ""
            top1_name = filtered[0][name_col]
            top1_score = filtered[0][score_col]
            
            try:
                match = re.search(r'\{.*\}', resp_content, re.DOTALL)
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
                        comment = parsed.get('comment', "") + " (Unvalidated match, using top filtered)"
                else:
                    comment = "Could not parse JSON from LLM response"
            except Exception as e:
                comment = f"Error parsing LLM response: {e}"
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
    return results

if __name__ == "__main__":
    pass
