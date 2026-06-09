import csv
import sys
import re
import os
import json
from difflib import SequenceMatcher
from ollama import chat
from ollama import ChatResponse
from functools import lru_cache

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

MAX_CANDIDATES_TO_LLM = 500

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
def _normalize_gpu_text(text):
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
        
    keywords = ['ryzen', 'threadripper', 'epyc', 'xeon', 'rtx', 'gtx', 'geforce', 'radeon', 'intel', 'amd', 'laptop', 'embedded', 'blackwell', 'ada', 'super', 'apple']
    for kw in keywords:
        text = re.sub(r'(' + re.escape(kw) + r')', r' \1 ', text)
        
    text = text.replace('laptop', ' laptop ').replace('embedded', ' embedded ')
    text = re.sub(r'(?<=\d)[loO](?=\d)', '0', text)
    text = re.sub(r'([a-z])([0-9])', r'\1 \2', text)
    text = re.sub(r'([0-9])([a-z])', r'\1 \2', text)
    
    # Correct brand confusion mistakes:
    # E.g. user typed rx 5070 or rx 3080 (which are NVIDIA RTX cards)
    text = re.sub(r'\brx\s+(?=[12345][0-9]{3}|16[0-9]{2})', 'rtx ', text)
    # E.g. user typed rtx 7900 or rtx 6800 (which are AMD RX cards)
    text = re.sub(r'\brtx\s+(?=[56789][0-9]00)', 'rx ', text)
    
    text = re.sub(r'[^a-z0-9]+', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()

def _strip_code_fences(text):
    cleaned = text.strip()
    cleaned = re.sub(r'^```(?:json|text)?\s*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'\s*```$', '', cleaned)
    return cleaned.strip()

def normalize_gpu_name_with_llm(user_input):
    model_name = os.getenv("OLLAMA_MODEL", "nikosvolos2003/hardware-extractor-tuned-ministral:latest")
    system_content = """You are an expert GPU nomenclature specialist.
Extract the core model identifier from the user's query.
GUIDELINES:
1. Remove brand names like NVIDIA, AMD, Radeon, or GeForce.
2. Preserve model numbers (e.g., 4090, 7900).
3. Keep performance suffixes like XT, XTX, Ti, SUPER.
4. Crucially distinguish between Desktop and Laptop/Mobile/Max-Q versions.
5. For Apple Silicon, keep the 'M' series and core counts (e.g., M3 Max 40-core).
6. If the query is descriptive (e.g. 'NVIDIA top model'), return the most likely specific identifier (e.g. 'RTX 4090').
7. Output ONLY the core model identifier.
"""
    try:
        response = chat(model=model_name, messages=[{'role': 'system', 'content': system_content}, {'role': 'user', 'content': f"Extract GPU model from: '{user_input}'"}])
        result = _strip_code_fences(response.message.content.strip())
        return result.split('\n')[0].replace('Output:', '').strip()
    except: return user_input

def _score_gpu_match(query_text, query_tokens, gpu_name):
    c_norm = _normalize_gpu_text(gpu_name)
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
    family_words = {'threadripper', 'xeon', 'epyc', 'ryzen', 'core', 'rtx', 'gtx', 'rx', 'arc', 'apple', 'ultra', 'pro', 'max', 'super', 'ti', 'laptop', 'embedded', 'blackwell', 'ada'}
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

def filter_gpus(gpus, normalized_query):
    if not normalized_query: return []
    query_text = _normalize_gpu_text(normalized_query)
    query_tokens = query_text.split()
    if not query_tokens: return []
    
    scored = []
    for gpu in gpus:
        name_val = gpu.get('gpu_name') or gpu.get('GPU Name')
        if not name_val: continue
        score = _score_gpu_match(query_text, query_tokens, name_val)
        scored.append((score, gpu))
    
    # Sort by score descending
    scored.sort(key=lambda item: (-item[0], len(item[1].get('gpu_name') or item[1].get('GPU Name') or ""), item[1].get('gpu_name') or item[1].get('GPU Name') or ""))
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
    model_name = os.getenv("OLLAMA_MODEL", "nikosvolos2003/hardware-extractor-tuned-ministral:latest")
    system_msg = """You are an elite GPU benchmark analyst.
Your mission is to map user queries to the precise canonical entry in our benchmark database.

ANALYTICAL FRAMEWORK:
1. Prioritize exact model number matches.
2. Strict adherence to 'Ti', 'SUPER', 'XT' suffixes.
3. Mobile/Laptop/Max-Q variants MUST be matched to their mobile counterparts in the list.
4. For Apple Silicon, match core counts (e.g., 30-core vs 40-core) exactly.
5. Return the 'geekbench_opencl' score exactly as it appears in the CSV.
6. If no exact match exists, pick the most logical high-performance counterpart based on your technical knowledge.
"""
    prompt = f"""
USER QUERY: '{gpu_name}'
NORMALIZED SEARCH KEY: '{normalized_query}'

DATABASE SNIPPET (CSV):
{filtered_csv}

TASK: Return the best matching entry as JSON.
JSON STRUCTURE:
{{
  "comment": "Brief technical matching rationale",
  "name": "Exact GPU name from the list",
  "score": integer_opencl_score
}}
"""
    try:
        response = chat(model=model_name, messages=[{'role': 'system', 'content': system_msg}, {'role': 'user', 'content': prompt}])
        result = _strip_code_fences(response.message.content.strip())
        parsed = {}
        try: parsed = json.loads(result)
        except:
            match = re.search(r'-?\d+', result)
            if match: return json.dumps({'comment': 'extracted', 'score': int(match.group())})
        if parsed and 'name' in parsed:
            picked_name = str(parsed['name']).strip().lower()
            lines = filtered_csv.strip().split('\n')
            if len(lines) > 1:
                for line in lines[1:]:
                    parts = line.split(',')
                    if len(parts) >= 2:
                        if picked_name == parts[0].strip().lower():
                            return json.dumps({'comment': parsed.get('comment', 'validated'), 'score': int(float(parts[1].replace(',', ''))), 'name': parts[0].strip()})
        if 'score' in parsed: return json.dumps(parsed)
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
