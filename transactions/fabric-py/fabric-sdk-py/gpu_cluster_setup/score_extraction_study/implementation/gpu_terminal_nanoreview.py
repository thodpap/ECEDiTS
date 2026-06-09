import csv
import sys
import re
import os
from difflib import SequenceMatcher
from ollama import chat
from ollama import ChatResponse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DESKTOP_GPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../../../../../../score_extraction_benchmarks/benchmarks_source/nanoreview/desktop_gpu_nanoreview.csv')
LAPTOP_GPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../../../../../../score_extraction_benchmarks/benchmarks_source/nanoreview/laptop_gpu_nanoreview.csv')
MAX_CANDIDATES_TO_LLM = 10


def _parse_source_selection(argv):
	"""Parse source selection from argv. Supports: desktop, laptop, both."""
	if len(argv) <= 1:
		return 'both'

	arg = argv[1].strip().lower()
	if arg.startswith('--source='):
		arg = arg.split('=', 1)[1].strip().lower()

	if arg not in {'desktop', 'laptop', 'both'}:
		print('Error: source must be one of desktop, laptop, both', file=sys.stderr)
		sys.exit(1)

	return arg


def _get_csv_paths_for_source(source):
	if source == 'desktop':
		return [DESKTOP_GPU_CSV_PATH]
	if source == 'laptop':
		return [LAPTOP_GPU_CSV_PATH]
	return [DESKTOP_GPU_CSV_PATH, LAPTOP_GPU_CSV_PATH]


def load_gpu_list(csv_paths):
	"""Load and merge GPU rows from multiple CSV files."""
	gpus = []
	seen = set()
	try:
		for csv_path in csv_paths:
			with open(csv_path, 'r', encoding='utf-8') as f:
				reader = csv.DictReader(f)
				for row in reader:
					gpu_name = row.get('gpu_name', '').strip()
					gpu_mark = row.get('geekbench_opencl', '').strip()
					if not gpu_name:
						continue
					key = (gpu_name.lower(), gpu_mark)
					if key in seen:
						continue
					seen.add(key)
					gpus.append({'gpu_name': gpu_name, 'geekbench_opencl': gpu_mark})
	except Exception as e:
		print(f"Error loading CSV: {e}")
		sys.exit(1)
	return gpus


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
    system_content = """You are a strict GPU model name extractor.
Your ONLY job is to extract the core model identifier from the user input.
1. DO NOT change generation numbers (e.g., '4070' must stay '4070').
2. DO NOT substitute brands (e.g., do not turn '7900' into '4090').
3. Output ONLY the model ID.

Examples:
- Input: 'nvidia rtx 4090 card' -> Output: '4090'
- Input: '7900xtx' -> Output: '7900xtx'
- Input: 'laptop 3060 mobile' -> Output: '3060 mobile'
"""
    prompt = f"Input: '{user_input}'\nOutput:"
    try:
        response = chat(
            model=model_name,
            messages=[
                {'role': 'system', 'content': system_content},
                {'role': 'user', 'content': prompt}
            ]
        )
        result = _strip_code_fences(response.message.content.strip())
        result = result.split('\n')[0].replace('Output:', '').strip()
        return result
    except Exception as e:
        return user_input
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
	"""Read input, normalize with LLM, then filter by normalized query only."""
	gpus = load_gpu_list(_get_csv_paths_for_source(source))

	try:
		user_input = input().strip()
	except (EOFError, KeyboardInterrupt):
		return "", "", []

	if not user_input:
		return "", "", []

	try:
		normalized_query = normalize_gpu_name_with_llm(user_input)
	except Exception:
		normalized_query = user_input

	return user_input, normalized_query, filter_gpus(gpus, normalized_query)


def convert_filtered_to_csv(filtered_gpus):
	"""Convert filtered GPU list back to CSV string format."""
	if not filtered_gpus:
		return "gpu_name,geekbench_opencl\n"

	csv_content = "gpu_name,geekbench_opencl\n"
	for gpu in filtered_gpus:
		csv_content += f"{gpu['gpu_name']},{gpu['geekbench_opencl']}\n"

	return csv_content


def query_ollama_for_score(gpu_name, normalized_query, filtered_csv):
    model_name = os.getenv("OLLAMA_MODEL", "nikosvolos2003/hardware-extractor-tuned-ministral:latest")
    prompt = f"""
Context:
- User asked for: '{gpu_name}'
- Normalized search key: '{normalized_query}'
- Trusted benchmark database (filtered to top candidates):
{filtered_csv}

Your task:
1. Find the GPU in the list that best matches what the user was asking for.
2. CRITICAL: Return ONLY the exact 'geekbench_opencl' score from the list. Do not invent scores.
3. If exact match exists, use it.
4. If multiple similar options exist, prefer the closest name similarity.

Return ONLY valid JSON:
{{\"comment\": \"<brief explanation>\", \"score\": <geekbench_opencl score from list>, \"name\": \"<picked name from list>\"}}
"""
    try:
        response = chat(
            model=model_name,
            messages=[
                {'role': 'system','content': "You are a GPU benchmark database matcher expert. Your job is to find the correct score for the gpu from the provided list."},
                {'role': 'user','content': prompt}
            ]
        )
        result = _strip_code_fences(response.message.content.strip())
        
        parsed = {}
        try:
            parsed = json.loads(result)
        except:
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

        return json.dumps({'comment': 'failed to validate', 'score': -1})
    except Exception as e:
        return json.dumps({'comment': f'Error: {e}', 'score': -1})
def main():
	"""Single-run minimal CLI."""
	try:
		source = _parse_source_selection(sys.argv)
		gpu_name, normalized_query, filtered_gpus = get_live_input(source)
		if not gpu_name:
			return

		if not filtered_gpus:
			print('{"comment":"no candidate GPUs found","score":-1}')
			return

		filtered_csv = convert_filtered_to_csv(filtered_gpus)
		result = query_ollama_for_score(gpu_name, normalized_query, filtered_csv)
		print(result)
	except Exception as e:
		print(f"Error: {e}", file=sys.stderr)


if __name__ == "__main__":
	main()