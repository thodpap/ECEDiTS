import csv
import sys
import re
import json
import os
from difflib import SequenceMatcher
from ollama import chat
from ollama import ChatResponse
from functools import lru_cache

# Path resolution logic varies slightly, but we'll try to be robust
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
# Default paths
CPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../../score_extraction_benchmarks/benchmarks_source/nanoreview/desktop_cpu_nanoreview.csv')

# Search for the CSV if not found at default
if not os.path.exists(CPU_CSV_PATH):
    possible_paths = [
        os.path.join(SCRIPT_DIR, '../../../../../score_extraction_benchmarks/benchmarks_source/nanoreview/desktop_cpu_nanoreview.csv'),
        os.path.join(SCRIPT_DIR, '../../../../../../score_extraction_benchmarks/benchmarks_source/nanoreview/desktop_cpu_nanoreview.csv'),
        os.path.join(SCRIPT_DIR, '../benchmarks_source/nanoreview/desktop_cpu_nanoreview.csv'),
        os.path.join(SCRIPT_DIR, '../../benchmarks_source/nanoreview/desktop_cpu_nanoreview.csv')
    ]
    for p in possible_paths:
        if os.path.exists(p):
            CPU_CSV_PATH = p
            break

MAX_CANDIDATES_TO_LLM = 500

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

@lru_cache(maxsize=65536)
def levenshtein_distance(s1, s2):
    if len(s1) < len(s2):
        return levenshtein_distance(s2, s1)
    if len(s2) == 0:
        return len(s1)
    previous_row = range(len(s2) + 1)
    for i, c1 in enumerate(s1):
        current_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = previous_row[j + 1] + 1
            deletions = current_row[j] + 1
            substitutions = previous_row[j] + (c1 != c2)
            current_row.append(min(insertions, deletions, substitutions))
        previous_row = current_row
    return previous_row[-1]

@lru_cache(maxsize=131072)
def string_similarity(s1, s2):
    if not s1 or not s2:
        return 0.0
    if s1 == s2:
        return 1.0
    len1, len2 = len(s1), len(s2)
    max_len = max(len1, len2)
    if max_len == 0:
        return 0.0
    if (1.0 - abs(len1 - len2) / max_len) < 0.6:
        return 0.0
    dist = levenshtein_distance(s1, s2)
    return 1.0 - (dist / max_len)

@lru_cache(maxsize=16384)
def _normalize_cpu_text(text):
    if not text:
        return ""
    text = text.lower()
    text = text.split('@', 1)[0]
    text = text.replace('(tm)', ' ').replace('(r)', ' ')
    
    replacements = {
        'theadripper': 'threadripper',
        'threadpripper': 'threadripper',
        'thrfeadripper': 'threadripper',
        'xeo3n': 'xeon',
        'xen': 'xeon',
        'ep9yc': 'epyc',
        'epyck': 'epyc',
        'ezpyc': 'epyc',
        'rxt': 'rtx',
        'rtxx': 'rtx',
        'rttx': 'rtx',
        'suepr': 'super',
        'maax': 'max',
        'riyzen': 'ryzen',
        'ryzn': 'ryzen',
        'lptp': 'laptop',
        'lptop': 'laptop',
        'laptoop': 'laptop',
        'lap2top': 'laptop',
        'emedded': 'embedded',
        'emb': 'embedded'
    }
    
    for word, rep in replacements.items():
        text = text.replace(word, rep)
        
    # Programmatic Ryzen abbreviation expansion: r9/r7/r5/r3 -> ryzen 9/7/5/3
    text = re.sub(r'\br9\b', 'ryzen 9', text)
    text = re.sub(r'\br7\b', 'ryzen 7', text)
    text = re.sub(r'\br5\b', 'ryzen 5', text)
    text = re.sub(r'\br3\b', 'ryzen 3', text)
    
    keywords = ['ryzen', 'threadripper', 'epyc', 'xeon', 'rtx', 'gtx', 'geforce', 'radeon', 'intel', 'amd', 'laptop', 'embedded', 'blackwell', 'ada', 'super', 'apple']
    for kw in keywords:
        text = re.sub(r'(' + re.escape(kw) + r')', r' \1 ', text)
        
    text = text.replace('laptop', ' laptop ').replace('embedded', ' embedded ')
    text = re.sub(r'(?<=\d)[loO](?=\d)', '0', text)
    text = re.sub(r'([a-z])([0-9])', r'\1 \2', text)
    text = re.sub(r'([0-9])([a-z])', r'\1 \2', text)
    text = re.sub(r'[^a-z0-9]+', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()

def _strip_code_fences(text):
    cleaned = text.strip()
    cleaned = re.sub(r'^```(?:json|text)?\s*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\s*```$', '', cleaned)
    return cleaned.strip()

def normalize_cpu_name_with_llm(user_input):
    model_name = os.getenv("OLLAMA_MODEL", "nikosvolos2003/hardware-extractor-tuned-ministral:latest")
    system_content = """You are an expert hardware nomenclature specialist.
Your task is to isolate the core model identifier from a hardware query.
GUIDELINES:
1. Strip brand names (Intel, AMD) and generic terms (CPU, processor, core).
2. Keep generation and performance tier identifiers (e.g., i7, Ryzen 9, Ultra 7).
3. Preserve all suffixes (K, KF, X, X3D, G) as they are critical for benchmarking.
4. If a brand like 'Apple' is mentioned, keep the 'M' series designation (e.g., M2 Max).
5. If the query is descriptive (e.g. '14th gen flagship'), return the most likely specific model identifier (e.g. '14900K').
6. Output ONLY the cleaned, canonical-style model string.
"""
    prompt = f"Extract model from: '{user_input}'"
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
    c_norm = _normalize_cpu_text(cpu_name)
    if not query_text or not c_norm:
        return 0
        
    q_words = query_tokens
    c_words = c_norm.split()
    q_set = set(q_words)
    c_set = set(c_words)
    
    score = 0
    
    # 1. Exact match bonus
    if query_text == c_norm:
        score += 1500
        
    # 2. Word overlap scoring
    family_words = {'threadripper', 'xeon', 'epyc', 'ryzen', 'core', 'celeron', 'pentium', 'apple', 'ultra', 'pro', 'max', 'super', 'ti', 'laptop', 'embedded'}
    for w in q_words:
        if w in c_set:
            if w in family_words:
                score += 150
            else:
                score += 50
        else:
            best_sim = 0
            for cw in c_words:
                sim = string_similarity(w, cw)
                if sim > best_sim:
                    best_sim = sim
            if best_sim >= 0.8:
                score += best_sim * 60
            elif best_sim >= 0.6:
                score += best_sim * 20
            
    # Helper to convert alpha-digits (e.g. 5o050 -> 50050) for final comparison
    def get_digits_clean(t):
        t_cleaned = re.sub(r'[looiOIsSbBzZgG]', lambda m: {
            'l':'1','o':'0','O':'0','I':'1','s':'5','S':'5','b':'8','B':'8','z':'2','Z':'2','g':'9','G':'9','i':'1'
        }.get(m.group(), m.group()), t)
        return "".join(re.findall(r'\d', t_cleaned))

    # 3. Digit matching
    q_digits = get_digits_clean(query_text)
    c_digits = get_digits_clean(c_norm)
    
    if q_digits and c_digits:
        if q_digits == c_digits:
            score += 600
        else:
            digit_sim = string_similarity(q_digits, c_digits)
            if digit_sim >= 0.7:
                score += digit_sim * 400
            elif q_digits in c_digits or c_digits in q_digits:
                score += 200
                
    # 4. Strict Suffix matching
    suffix_families = [
        {'k', 'kf', 'ks'},
        {'x', 'x3d'},
        {'ti', 'super'},
        {'xt', 'xtx'},
        {'wx', 'pro'},
        {'p', 'f'}
    ]
    
    for family in suffix_families:
        q_suf = q_set.intersection(family)
        c_suf = c_set.intersection(family)
        if q_suf and c_suf:
            if q_suf != c_suf:
                score -= 300
            else:
                score += 150
        elif q_suf != c_suf:
            score -= 100

    # 5. Laptop/Mobile consistency
    q_laptop = 'laptop' in q_set or 'mobile' in q_set or 'lptp' in query_text or 'lptop' in query_text
    c_laptop = 'laptop' in c_set or 'mobile' in c_set or 'lptp' in c_norm or 'lptop' in c_norm
    if q_laptop != c_laptop:
        score -= 300
        
    # 6. Apple silicon generation
    q_apple = 'apple' in q_set or any(w.startswith('m') and len(w) > 1 and w[1].isdigit() for w in q_words)
    c_apple = 'apple' in c_set or any(w.startswith('m') and len(w) > 1 and w[1].isdigit() for w in c_words)
    if q_apple and c_apple:
        score += 200
        q_m = [w for w in q_words if w.startswith('m') and len(w) > 1 and w[1].isdigit()]
        c_m = [w for w in c_words if w.startswith('m') and len(w) > 1 and w[1].isdigit()]
        if q_m and c_m:
            if q_m[0] == c_m[0]:
                score += 400
            else:
                score -= 500
                
    # 7. Sequence similarity
    overall_sim = string_similarity(query_text, c_norm) * 200
    score += overall_sim
    
    # 8. Start/end match bonus
    if c_norm.startswith(query_text) or query_text.startswith(c_norm):
        score += 100

    return score

def filter_cpus(cpus, normalized_query):
    if not normalized_query: return []
    query_text = _normalize_cpu_text(normalized_query)
    query_tokens = query_text.split()
    if not query_tokens: return []
    
    scored_cpus = []
    for cpu in cpus:
        name_val = cpu.get('CPU Name') or cpu.get('cpu_name')
        if not name_val: continue
        score = _score_cpu_match(query_text, query_tokens, name_val)
        scored_cpus.append((score, cpu))
    
    # Sort by score descending
    scored_cpus.sort(key=lambda item: (-item[0], len(item[1].get('CPU Name') or item[1].get('cpu_name') or ""), item[1].get('CPU Name') or item[1].get('cpu_name') or ""))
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
    csv_content = "cpu_name,single_core,multi_core\n"
    for cpu in filtered_cpus:
        csv_content += f"{cpu['cpu_name']},{cpu['single_core']},{cpu['multi_core']}\n"
    return csv_content

def query_ollama_for_score(cpu_name, normalized_query, filtered_csv, top_fallback_cpu):
    model_name = os.getenv("OLLAMA_MODEL", "nikosvolos2003/hardware-extractor-tuned-ministral:latest")
    system_msg = """You are an elite hardware benchmark matching engine.
Your goal is to map a user's hardware query to the most accurate entry in the provided database snippet.

PRECISION RULES:
1. Exact match on model number and suffix (K, KF, X, X3D) is mandatory if it exists.
2. Distinguish between 'Ultra' and 'Core' series.
3. Ensure the 'multi_core' score is copied exactly from the CSV data provided.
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
  "score": integer_multi_core_score,
  "single_core": integer_single_core_score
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
            if match: return json.dumps({'comment': 'extracted from text', 'score': int(match.group())})
        if parsed and 'name' in parsed:
            picked_name = str(parsed['name']).strip().lower()
            lines = filtered_csv.strip().split('\n')
            if len(lines) > 1:
                for line in lines[1:]:
                    parts = line.split(',')
                    if len(parts) >= 3:
                        cand_name = parts[0].strip()
                        cand_single = parts[1].strip()
                        cand_multi = parts[2].strip()
                        if picked_name == cand_name.lower() or cand_name.lower() in picked_name:
                            return json.dumps({
                                'comment': parsed.get('comment', 'matched and validated'),
                                'score': int(float(cand_multi.replace(',', ''))),
                                'single_core': int(float(cand_single.replace(',', ''))),
                                'name': cand_name
                            })
        if 'score' in parsed: return json.dumps(parsed)
    except Exception: pass
    if top_fallback_cpu:
        try:
            return json.dumps({
                'comment': 'fallback to top candidate', 
                'score': int(float(str(top_fallback_cpu['multi_core']).replace(',', ''))), 
                'single_core': int(float(str(top_fallback_cpu['single_core']).replace(',', ''))),
                'name': top_fallback_cpu['cpu_name']
            })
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
