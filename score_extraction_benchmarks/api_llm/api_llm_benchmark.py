import csv
import os
import time
import json
import re
import sys
import google.generativeai as genai
from google.api_core import retry

# Reusing the smart filtering logic from local_llm
try:
    from local_llm.cpu.cpu_terminal_passmark import filter_cpus
    from local_llm.gpu.gpu_terminal_nanoreview import filter_gpus
except ImportError:
    import sys
    sys.path.append(os.path.join(os.path.dirname(__file__), '../local_llm'))
    from cpu.cpu_terminal_passmark import filter_cpus
    from gpu.gpu_terminal_nanoreview import filter_gpus

# Configure Gemini
def _ensure_configured():
    api_key = os.getenv("GOOGLE_API_KEY")
    if api_key:
        genai.configure(api_key=api_key)
    else:
        print("Warning: GOOGLE_API_KEY not found in environment variables.")

# Use Gemini 3.1 Flash Lite as per user's table (Higher RPM/RPD)
GEN_MODEL_NAME = "models/gemini-3.1-flash-lite"

def load_csv(path):
    data = []
    if not os.path.exists(path):
        return []
    with open(path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            data.append(row)
    return data

@retry.Retry(predicate=retry.if_exception_type(Exception))
def call_gemini_generative(prompt, system_prompt=None):
    """Call Gemini Generative API with automatic retry for 429 errors."""
    _ensure_configured()
    model = genai.GenerativeModel(
        model_name=GEN_MODEL_NAME,
        system_instruction=system_prompt
    )
    response = model.generate_content(prompt)
    return response.text

def benchmark_api_llm(test_file, csv_path, hardware_type, name_col, score_col):
    _ensure_configured()
    candidates_db = load_csv(csv_path)
    results = []
    with open(test_file, 'r') as f:
        queries = [line.strip() for line in f if line.strip()]

    print(f"🧠 Benchmarking {len(queries)} queries using {GEN_MODEL_NAME} (Reasoning mode)...")
    print(f"⚠️  Note: Respecting 15 RPM limit (4s delay between queries).")
    
    for q in queries:
        start = time.time()
        
        # Step 1: Pre-filter to Top 15 (Context for the LLM)
        if hardware_type == 'cpu':
            filtered = filter_cpus(candidates_db, q)
        else:
            filtered = filter_gpus(candidates_db, q)
            
        if not filtered:
            results.append({
                "query": q, "top1_name": "N/A", "top1_score": -1,
                "comment": "No candidates found", "top3_names": [], "latency": (time.time() - start) * 1000
            })
            continue

        # Step 2: Ask Gemini to choose the best match from the list
        try:
            # Format the candidates into a small CSV string for the prompt
            candidates_str = f"{name_col},{score_col}\n"
            for item in filtered[:15]:
                candidates_str += f"{item[name_col]},{item[score_col]}\n"
            
            sys_msg = "You are a hardware benchmark specialist. Your task is to match a messy user input to the correct canonical entry in a provided database."
            prompt = f"""
I am looking for the benchmark score for: '{q}'

Here is a list of the 15 most likely candidates from my database:
{candidates_str}

Your task:
1. Identify which entry in the list is the absolute best match for '{q}'.
2. Note the EXACT score associated with that entry.
3. Return ONLY valid JSON.

Structure:
{{"comment": "<your reasoning>", "name": "<clean name from list>", "score": <number from list>}}
"""
            resp_raw = call_gemini_generative(prompt, sys_msg)
            
            # Robust JSON parsing
            clean_json = re.sub(r'^```json\s*|\s*```$', '', resp_raw.strip(), flags=re.IGNORECASE)
            match = re.search(r'\{.*\}', clean_json, re.DOTALL)
            
            if match:
                parsed = json.loads(match.group())
                picked_name = str(parsed.get('name', '')).strip()
                picked_score = parsed.get('score', -1)
                comment = parsed.get('comment', 'Success')
                
                # Double-check that Gemini didn't invent a score
                actual_record = next((i for i in filtered[:15] if i[name_col].lower() == picked_name.lower()), None)
                if actual_record:
                    top1_name = actual_record[name_col]
                    top1_score = actual_record[score_col]
                else:
                    top1_name = picked_name
                    top1_score = picked_score
                    comment += " (Manual override: Picked entry outside string-match list)"
            else:
                raise ValueError("Response was not JSON")

        except Exception as e:
            print(f"Failed query '{q}': {e}")
            top1_name = filtered[0][name_col]
            top1_score = filtered[0][score_col]
            comment = f"Fallback to Fuzzy (Reason: {str(e)[:40]})"

        latency = (time.time() - start) * 1000
        top3_names = [item[name_col] for item in filtered[:3]]
        
        results.append({
            "query": q,
            "top1_name": top1_name,
            "top1_score": top1_score,
            "comment": comment,
            "top3_names": top3_names,
            "latency": latency
        })
        
        # Respect 15 RPM quota (1 call per query, so we need a 4.1s gap)
        time.sleep(4.1) 

    return results

if __name__ == "__main__":
    pass
