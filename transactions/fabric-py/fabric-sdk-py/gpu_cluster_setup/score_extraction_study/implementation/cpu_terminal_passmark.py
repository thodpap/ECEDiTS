import csv
import sys
import re
import json
import os
from difflib import SequenceMatcher
from ollama import chat
from ollama import ChatResponse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../../../../../../score_extraction_benchmarks/benchmarks_source/passmark/cpu_benchmark_list.csv')
MAX_CANDIDATES_TO_LLM = 10

def load_cpu_list(csv_path):
    """Load CPU list from CSV file"""
    cpus = []
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                cpus.append(row)
    except Exception as e:
        print(f"Error loading CSV: {e}")
        sys.exit(1)
    return cpus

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

def string_similarity(s1, s2):
    if not s1 or not s2:
        return 0.0
    if s1 == s2:
        return 1.0
    dist = levenshtein_distance(s1, s2)
    max_len = max(len(s1), len(s2))
    return 1.0 - (dist / max_len)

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
        print(f"🤖 [Ollama] Normalizing CPU name using {model_name}...", file=sys.stderr)
        response = chat(
            model=model_name,
            messages=[
                {'role': 'system', 'content': system_content},
                {'role': 'user', 'content': prompt}]
        )
        result = _strip_code_fences(response.message.content.strip())
        result = result.split('\n')[0].replace('Output:', '').strip()
        print(f"✅ [Ollama] Normalized to: {result}", file=sys.stderr)
        return result if result else user_input
    except Exception as e:
        print(f"⚠️ [Ollama] Normalization failed: {e}", file=sys.stderr)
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
    """Read input, normalize with LLM, then filter by normalized query only."""
    cpus = load_cpu_list(CPU_CSV_PATH)

    try:
        user_input = input().strip()
    except (EOFError, KeyboardInterrupt):
        return "", "", []

    if not user_input:
        return "", "", []

    try:
        normalized_query = normalize_cpu_name_with_llm(user_input)
    except Exception:
        normalized_query = user_input

    return user_input, normalized_query, filter_cpus(cpus, normalized_query)

def convert_filtered_to_csv(filtered_cpus):
    """Convert filtered CPU list back to CSV string format"""
    if not filtered_cpus:
        return "CPU Name,CPU Mark\n"
    
    csv_content = "CPU Name,CPU Mark\n"
    for cpu in filtered_cpus:
        csv_content += f"{cpu['CPU Name']},{cpu['CPU Mark']}\n"
    
    return csv_content

def query_ollama_for_score(cpu_name, normalized_query, filtered_csv, top_fallback_cpu):
    model_name = os.getenv("OLLAMA_MODEL", "nikosvolos2003/hardware-extractor-tuned-ministral:latest")
    prompt = f"""
Pick the best match for: '{cpu_name}' from the candidates list below.
CRITICAL: You MUST select the 'CPU Mark' score exactly as it appears in the list.
Do not invent or estimate scores.
If multiple similar names exist, pick the one that matches the user's input most closely.

Return ONLY valid JSON:
{{\"comment\":\"<why you picked this>\",\"score\":<exact CPU Mark from list>, \"name\": \"<picked name from list>\"}}

Candidates:
{filtered_csv}
"""
    try:
        print(f"🤖 [Ollama] Querying score for {cpu_name} using {model_name}...", file=sys.stderr)
        response = chat(
            model=model_name,
            messages=[
                {'role': 'system', 'content':"You are a hardware benchmark database matcher. Your job is to return the correct score from the provided candidate list."},
                {'role': 'user', 'content': prompt}]
        )
        result = _strip_code_fences(response.message.content.strip())
        
        # Parse JSON
        parsed = {}
        try:
            parsed = json.loads(result)
        except (json.JSONDecodeError, ValueError):
            match = re.search(r'-?\d+', result)
            if match:
                return json.dumps({'comment': 'extracted from text', 'score': int(match.group())})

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
             return json.dumps(parsed)

    except Exception as e:
        print(f"⚠️ [Ollama] Query failed: {e}", file=sys.stderr)
    
    if top_fallback_cpu:
        try:
            score_str = str(top_fallback_cpu['CPU Mark']).replace(',', '')
            score_val = int(float(score_str))
            return json.dumps({
                'comment': 'fallback to top candidate',
                'score': score_val,
                'name': top_fallback_cpu['CPU Name']
            })
        except:
            pass
    
    return json.dumps({'comment': 'no match found', 'score': -1})
def main():
    """Single-run minimal CLI."""
    try:
        cpu_name, normalized_query, filtered_cpus = get_live_input()
        if not cpu_name:
            return

        if not filtered_cpus:
            print('{"comment":"no candidate CPUs found","score":-1}')
            return

        # Print filtered candidates
        print(f"\n=== Filtered Candidates ({len(filtered_cpus)}) ===")
        for i, cpu in enumerate(filtered_cpus[:20], 1):
            print(f"{i}. {cpu['CPU Name']} | {cpu['CPU Mark']}")
        if len(filtered_cpus) > 20:
            print(f"... and {len(filtered_cpus) - 20} more")
        print()

        filtered_csv = convert_filtered_to_csv(filtered_cpus)
        top_fallback = filtered_cpus[0] if filtered_cpus else None
        result = query_ollama_for_score(cpu_name, normalized_query, filtered_csv, top_fallback)
        print(result)
    except Exception as e:
        print(json.dumps({'comment': f'error: {e}', 'score': -1}))

if __name__ == "__main__":
    main()