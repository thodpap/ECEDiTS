import csv
import sys
import re
import json
import os
from difflib import SequenceMatcher
from ollama import chat
from ollama import ChatResponse

# Path resolution logic varies slightly, but we'll try to be robust
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# Default fallback path
CPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../../score_extraction_benchmarks/benchmarks_source/passmark/cpu_benchmark_list.csv')

# Search for the CSV if not found at default
if not os.path.exists(CPU_CSV_PATH):
    possible_paths = [
        os.path.join(SCRIPT_DIR, '../../../../../score_extraction_benchmarks/benchmarks_source/passmark/cpu_benchmark_list.csv'),
        os.path.join(SCRIPT_DIR, '../../../../../../score_extraction_benchmarks/benchmarks_source/passmark/cpu_benchmark_list.csv'),
        os.path.join(SCRIPT_DIR, '../benchmarks_source/passmark/cpu_benchmark_list.csv'),
        os.path.join(SCRIPT_DIR, '../../benchmarks_source/passmark/cpu_benchmark_list.csv')
    ]
    for p in possible_paths:
        if os.path.exists(p):
            CPU_CSV_PATH = p
            break

MAX_CANDIDATES_TO_LLM = 15

def load_cpu_list(csv_path):
    cpus = []
    try:
        if not os.path.exists(csv_path):
             return []
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                cpus.append(row)
    except Exception:
        return []
    return cpus

def _normalize_cpu_text(text):
    text = text.lower()
    text = text.split('@', 1)[0]
    text = text.replace('(tm)', ' ').replace('(r)', ' ')
    text = re.sub(r'[^a-z0-9]+', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()

def _strip_code_fences(text):
    cleaned = text.strip()
    cleaned = re.sub(r'^```(?:json|text)?\s*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\s*```$', '', cleaned)
    return cleaned.strip()

def normalize_cpu_name_with_llm(user_input):
    model_name = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
    system_content = """You are a strict CPU model name extractor. 
Your ONLY job is to extract the core model identifier from the user input.
1. DO NOT change numbers (e.g., if user says '13700', do not change to '13900').
2. DO NOT add brands like 'Intel', 'AMD', or 'Ryzen' if they are not in the input.
3. Output ONLY the core model ID.

Examples:
- Input: 'i7 13700k' -> Output: '13700k'
- Input: 'ryzen 5 3600' -> Output: '3600'
- Input: 'my cpu is a 12900k intel' -> Output: '12900k'
"""
    prompt = f"Input: '{user_input}'\nOutput:"
    try:
        response = chat(
            model=model_name,
            messages=[
                {'role': 'system', 'content': system_content},
                {'role': 'user', 'content': prompt}]
        )
        result = _strip_code_fences(response.message.content.strip())
        result = result.split('\n')[0].replace('Output:', '').strip()
        return result if result else user_input
    except Exception:
        return user_input

def _score_cpu_match(query_text, query_tokens, cpu_name):
    name_text = _normalize_cpu_text(cpu_name)
    if not name_text: return 0
    name_tokens = name_text.split()
    name_token_set = set(name_tokens)
    score = 0.0
    matched = False
    if query_text == name_text:
        score += 300
        matched = True
    if query_text and query_text in name_text:
        score += 120
        matched = True
    for token in query_tokens:
        if token in name_token_set:
            score += 40
            matched = True
            continue
        if any(name_token.startswith(token) for name_token in name_tokens):
            score += 22
            matched = True
            continue
        if any(token in name_token for name_token in name_tokens):
            score += 12
            matched = True
    score += SequenceMatcher(None, query_text, name_text).ratio() * 60
    return score if matched else 0

def filter_cpus(cpus, normalized_query):
    if not normalized_query: return []
    query_text = _normalize_cpu_text(normalized_query)
    query_tokens = query_text.split()
    if not query_tokens: return []
    scored_cpus = []
    for cpu in cpus:
        score = _score_cpu_match(query_text, query_tokens, cpu['CPU Name'])
        if score > 0: scored_cpus.append((score, cpu))
    scored_cpus.sort(key=lambda item: (-item[0], len(item[1]['CPU Name']), item[1]['CPU Name']))
    return [cpu for _, cpu in scored_cpus[:MAX_CANDIDATES_TO_LLM]]

def get_live_input():
    cpus = load_cpu_list(CPU_CSV_PATH)
    if not cpus: return "", "", []
    try:
        user_input = input().strip()
    except (EOFError, KeyboardInterrupt):
        return "", "", []
    if not user_input: return "", "", []
    normalized_query = normalize_cpu_name_with_llm(user_input)
    return user_input, normalized_query, filter_cpus(cpus, normalized_query)

def convert_filtered_to_csv(filtered_cpus):
    csv_content = "CPU Name,CPU Mark\n"
    for cpu in filtered_cpus:
        csv_content += f"{cpu['CPU Name']},{cpu['CPU Mark']}\n"
    return csv_content

def query_ollama_for_score(cpu_name, normalized_query, filtered_csv, top_fallback_cpu):
    model_name = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
    system_msg = """You are an elite hardware benchmark matching engine.
Your goal is to map a user's hardware query to the most accurate entry in the provided database snippet.

PRECISION RULES:
1. Exact match on model number and suffix (K, KF, X, X3D) is mandatory if it exists.
2. Distinguish between 'Ultra' and 'Core' series.
3. Ensure the 'CPU Mark' score is copied exactly from the CSV data provided.
4. If no exact match exists, pick the most logical performance equivalent based on your extensive knowledge.
5. Provide a brief technical justification for your choice."""

    prompt = f"""
USER QUERY: '{cpu_name}'
NORMALIZED KEY: '{normalized_query}'

CANDIDATE DATABASE (CSV):
{filtered_csv}

INSTRUCTION: Identify the best match and return its data in JSON format.
JSON STRUCTURE:
{{
  "comment": "technical justification",
  "name": "Exact name from CSV",
  "score": integer_cpu_mark
}}
"""
    try:
        response = chat(
            model=model_name,
            messages=[
                {'role': 'system', 'content': system_msg},
                {'role': 'user', 'content': prompt}]
        )
        result = _strip_code_fences(response.message.content.strip())
        parsed = {}
        try:
            parsed = json.loads(result)
        except:
            match = re.search(r'-?\d+', result)
            if match: return json.dumps({'comment': 'extracted from text', 'score': int(match.group()), 'name': 'Extracted'})
        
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
                                'comment': parsed.get('comment', 'matched and validated'),
                                'score': int(float(cand_score.replace(',', ''))),
                                'name': cand_name
                            })
        if 'score' in parsed: 
            if 'name' not in parsed: parsed['name'] = "Unknown"
            return json.dumps(parsed)
    except Exception: pass
    if top_fallback_cpu:
        try:
            return json.dumps({'comment': 'fallback to top candidate', 'score': int(float(str(top_fallback_cpu['CPU Mark']).replace(',', ''))), 'name': top_fallback_cpu['CPU Name']})
        except: pass
    return json.dumps({'comment': 'no match found', 'score': -1})

def main():
    try:
        cpu_name, normalized_query, filtered_cpus = get_live_input()
        if not cpu_name: return
        if not filtered_cpus:
            print('{"comment":"no candidate CPUs found","score":-1}')
            return
        filtered_csv = convert_filtered_to_csv(filtered_cpus)
        result = query_ollama_for_score(cpu_name, normalized_query, filtered_csv, filtered_cpus[0])
        print(result)
    except Exception as e:
        print(json.dumps({'comment': f'error: {e}', 'score': -1}))

if __name__ == "__main__":
    main()
