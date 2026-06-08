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
    # Use temperature 0.0 to enforce precision and prevent "creativity" or hallucinations
    response = model.generate_content(
        prompt, 
        generation_config=genai.types.GenerationConfig(temperature=0.0)
    )
    return response.text

def benchmark_api_llm(test_file, csv_path, hardware_type, name_col, score_col):
    _ensure_configured()
    candidates_db = load_csv(csv_path)
    results = []
    with open(test_file, 'r') as f:
        queries = [line.strip() for line in f if line.strip()]

    print(f"🧠 Benchmarking {len(queries)} queries using {GEN_MODEL_NAME} (Strict Match Mode)...")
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
            
            sys_msg = (
                "You are an elite hardware benchmark specialist. "
                "Your task is to precisely map user hardware queries to the correct canonical entry in a provided database. "
                "STRATEGY: \n"
                "1. Analyze the input for specific model numbers, suffixes (K, X, X3D), and mobile/laptop indicators.\n"
                "2. Look for exact matches in the provided candidate list first.\n"
                "3. If an exact match is not found, select the entry that shares the same generation and performance tier.\n"
                "4. CRITICAL: Distinguish between desktop and laptop/mobile versions. If the query says 'mobile', 'm', or 'laptop', you MUST pick a 'Mobile' or 'Laptop' entry from the list.\n"
                "5. NEVER use internal knowledge of scores; only return scores provided in the list.\n"
                "MANDATORY: Return the EXACT canonical name and score from the provided list in JSON format."
            )
            
            prompt = f"""
Target Query: '{q}'

Database Candidates (Top 15 likely matches):
{candidates_str}

Instruction:
Identify which entry from the list above represents the hardware in the Target Query. 
Note: If the user input is a partial ID (like '13700k'), match it to the full canonical name (like 'Intel Core i7-13700K').

Return ONLY JSON:
{{"name": "<exact name from list>", "score": <exact number from list>, "comment": "<brief reason>"}}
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
                
                # Validation: Force-sync with actual CSV record to prevent ANY hallucination
                actual_record = next((i for i in filtered[:15] if i[name_col].lower() == picked_name.lower()), None)
                
                if actual_record:
                    top1_name = actual_record[name_col]
                    top1_score = actual_record[score_col]
                else:
                    # If LLM failed to pick a name exactly as spelled, fallback to the #1 heuristic match
                    top1_name = filtered[0][name_col]
                    top1_score = filtered[0][score_col]
                    comment = f"LLM picked '{picked_name}' which was not in list. Falling back to heuristic #1."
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
        
        print(f"[{hardware_type.upper()}] Query: '{q}' -> Selected: '{top1_name}' ({top1_score}) | Latency: {latency:.1f}ms | Comment: {comment}")
        sys.stdout.flush()
        
        # Respect 15 RPM quota (1 call per query, so we need a 4.1s gap)
        time.sleep(4.1) 

    return results

if __name__ == "__main__":
    pass
