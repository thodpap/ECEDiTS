import csv
import sys
import re
import os
import json
from difflib import SequenceMatcher
from ollama import chat
from ollama import ChatResponse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# Default paths
DESKTOP_GPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../../score_extraction_benchmarks/benchmarks_source/nanoreview/desktop_gpu_nanoreview.csv')
LAPTOP_GPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../../score_extraction_benchmarks/benchmarks_source/nanoreview/laptop_gpu_nanoreview.csv')

# Search for the CSV if not found at default
if not os.path.exists(DESKTOP_GPU_CSV_PATH):
    possible_roots = [
        os.path.join(SCRIPT_DIR, '../../../../../score_extraction_benchmarks/benchmarks_source/nanoreview/'),
        os.path.join(SCRIPT_DIR, '../../../../../../score_extraction_benchmarks/benchmarks_source/nanoreview/'),
        os.path.join(SCRIPT_DIR, '../benchmarks_source/nanoreview/'),
        os.path.join(SCRIPT_DIR, '../../benchmarks_source/nanoreview/')
    ]
    for r in possible_roots:
        if os.path.exists(os.path.join(r, 'desktop_gpu_nanoreview.csv')):
            DESKTOP_GPU_CSV_PATH = os.path.join(r, 'desktop_gpu_nanoreview.csv')
            LAPTOP_GPU_CSV_PATH = os.path.join(r, 'laptop_gpu_nanoreview.csv')
            break

MAX_CANDIDATES_TO_LLM = 15

def _parse_source_selection(argv):
    if len(argv) <= 1: return 'both'
    arg = argv[1].strip().lower()
    if arg.startswith('--source='): arg = arg.split('=', 1)[1].strip().lower()
    if arg not in {'desktop', 'laptop', 'both'}: return 'both'
    return arg

def load_gpu_list(csv_paths):
    gpus = []
    seen = set()
    for csv_path in csv_paths:
        if not os.path.exists(csv_path): continue
        try:
            with open(csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    name = row.get('gpu_name', '').strip()
                    mark = row.get('geekbench_opencl', '').strip()
                    if name:
                        key = (name.lower(), mark)
                        if key not in seen:
                            seen.add(key)
                            gpus.append({'gpu_name': name, 'geekbench_opencl': mark})
        except: continue
    return gpus

def _normalize_gpu_text(text):
    text = text.lower().split('@', 1)[0]
    text = text.replace('(tm)', ' ').replace('(r)', ' ')
    text = re.sub(r'([a-z])([0-9])', r'\1 \2', text)
    text = re.sub(r'([0-9])([a-z])', r'\1 \2', text)
    text = re.sub(r'[^a-z0-9]+', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()

def _strip_code_fences(text):
    cleaned = text.strip()
    cleaned = re.sub(r'^```(?:json|text)?\s*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\s*```$', '', cleaned)
    return cleaned.strip()

def normalize_gpu_name_with_llm(user_input):
    model_name = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
    system_content = """You are an expert GPU nomenclature specialist.
Your task is to isolate the core model identifier from a hardware query.
GUIDELINES:
1. Strip brand names (Nvidia, AMD, Intel) and generic terms (GPU, card, graphics).
2. Keep generation and performance tier identifiers (e.g., RTX 4090, RX 7900 XTX).
3. Preserve all suffixes (XT, XTX, Ti, Super) as they are critical for benchmarking.
4. If a mobile/laptop version is mentioned, ensure 'Mobile' or 'Laptop' is preserved.
5. Output ONLY the cleaned, canonical-style model string.
"""
    try:
        response = chat(model=model_name, messages=[{'role': 'system', 'content': system_content}, {'role': 'user', 'content': f"Extract model from: '{user_input}'"}])
        result = _strip_code_fences(response.message.content.strip())
        return result.split('\n')[0].replace('Output:', '').strip()
    except: return user_input

def _score_gpu_match(query_text, query_tokens, gpu_name):
    name_text = _normalize_gpu_text(gpu_name)
    if not name_text: return 0
    name_tokens = name_text.split()
    name_token_set = set(name_tokens)
    
    # Keyword match score
    keyword_score = 0
    for token in query_tokens:
        if token in name_token_set:
            keyword_score += 50
        elif any(token in nt for nt in name_tokens):
            keyword_score += 20
            
    # Fuzzy match score
    fuzzy_score = SequenceMatcher(None, query_text, name_text).ratio() * 100
    
    # Bonus for exact start
    if name_text.startswith(query_text) or query_text.startswith(name_text):
        keyword_score += 30

    return keyword_score + fuzzy_score

def filter_gpus(gpus, normalized_query):
    if not normalized_query: return []
    query_text = _normalize_gpu_text(normalized_query)
    query_tokens = query_text.split()
    if not query_tokens: return []
    scored = []
    for gpu in gpus:
        score = _score_gpu_match(query_text, query_tokens, gpu['gpu_name'])
        if score > 0: scored.append((score, gpu))
    scored.sort(key=lambda item: (-item[0], len(item[1]['gpu_name']), item[1]['gpu_name']))
    return [gpu for _, gpu in scored[:MAX_CANDIDATES_TO_LLM]]

def get_live_input(source):
    paths = [DESKTOP_GPU_CSV_PATH, LAPTOP_GPU_CSV_PATH] if source == 'both' else ([DESKTOP_GPU_CSV_PATH] if source == 'desktop' else [LAPTOP_GPU_CSV_PATH])
    gpus = load_gpu_list(paths)
    if not gpus: return "", "", []
    try: user_input = input().strip()
    except: return "", "", []
    if not user_input: return "", "", []
    normalized_query = normalize_gpu_name_with_llm(user_input)
    return user_input, normalized_query, filter_gpus(gpus, normalized_query)

def convert_filtered_to_csv(filtered_gpus):
    csv_content = "gpu_name,geekbench_opencl\n"
    for gpu in filtered_gpus: csv_content += f"{gpu['gpu_name']},{gpu['geekbench_opencl']}\n"
    return csv_content

def query_ollama_for_score(gpu_name, normalized_query, filtered_csv, top_fallback_cpu):
    model_name = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
    system_msg = """You are an elite GPU benchmark matching engine.
Your goal is to map a user's GPU query to the most accurate entry in the provided database snippet.

PRECISION RULES:
1. Exact match on model number and suffix (Ti, Super, XT, XTX) is mandatory if it exists.
2. Distinguish between Desktop and Laptop/Mobile versions.
3. Ensure the 'geekbench_opencl' score is copied exactly from the CSV data provided.
4. If no exact match exists, pick the most logical performance equivalent based on your extensive knowledge.
5. Provide a brief technical justification for your choice."""

    prompt = f"""
USER QUERY: '{gpu_name}'
NORMALIZED KEY: '{normalized_query}'

CANDIDATE DATABASE (CSV):
{filtered_csv}

INSTRUCTION: Identify the best match and return its data in JSON format.
JSON STRUCTURE:
{{
  "comment": "technical justification",
  "name": "Exact name from CSV",
  "score": integer_opencl_score
}}
"""
    try:
        response = chat(model=model_name, messages=[{'role': 'system','content': system_msg}, {'role': 'user','content': prompt}])
        result = _strip_code_fences(response.message.content.strip())
        parsed = {}
        try: parsed = json.loads(result)
        except:
            match = re.search(r'-?\d+', result)
            if match: return json.dumps({'comment': 'extracted', 'score': int(match.group()), 'name': 'Extracted'})
        if parsed and 'name' in parsed:
            picked_name = str(parsed['name']).strip().lower()
            lines = filtered_csv.strip().split('\n')
            if len(lines) > 1:
                for line in lines[1:]:
                    parts = line.split(',')
                    if len(parts) >= 2:
                        cand_name = parts[0].strip()
                        cand_score = parts[1].strip()
                        if picked_name == cand_name.lower() or cand_name.lower() in picked_name:
                            return json.dumps({
                                'comment': parsed.get('comment', 'validated'),
                                'score': int(float(cand_score.replace(',', ''))),
                                'name': cand_name
                            })
        if 'score' in parsed:
            if 'name' not in parsed: parsed['name'] = "Unknown"
            return json.dumps(parsed)
    except: pass
    if top_fallback_cpu:
        try: return json.dumps({'comment': 'fallback', 'score': int(float(str(top_fallback_cpu['geekbench_opencl']).replace(',', ''))), 'name': top_fallback_cpu['gpu_name']})
        except: pass
    return json.dumps({'comment': 'no match', 'score': -1})

def main():
    try:
        source = _parse_source_selection(sys.argv)
        gpu_name, normalized_query, filtered_gpus = get_live_input(source)
        if not gpu_name: return
        if not filtered_gpus:
            print('{"comment":"no candidate GPUs found","score":-1}')
            return
        result = query_ollama_for_score(gpu_name, normalized_query, convert_filtered_to_csv(filtered_gpus), filtered_gpus[0])
        print(result)
    except Exception as e:
        print(json.dumps({'comment': f'error: {e}', 'score': -1}))

if __name__ == "__main__":
    main()
