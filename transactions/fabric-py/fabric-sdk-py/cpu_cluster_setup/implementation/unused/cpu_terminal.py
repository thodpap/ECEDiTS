import csv
import sys
import re
import os
from difflib import SequenceMatcher
from ollama import chat
from ollama import ChatResponse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DESKTOP_CPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../benchmarks_source/nanoreview/desktop_cpu_nanoreview.csv')
LAPTOP_CPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../benchmarks_source/nanoreview/laptop_processors_nanoreview.csv')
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
		return [DESKTOP_CPU_CSV_PATH]
	if source == 'laptop':
		return [LAPTOP_CPU_CSV_PATH]
	return [DESKTOP_CPU_CSV_PATH, LAPTOP_CPU_CSV_PATH]


def load_cpu_list(csv_paths):
	"""Load and merge CPU rows from multiple CSV files."""
	cpus = []
	seen = set()
	try:
		for csv_path in csv_paths:
			with open(csv_path, 'r', encoding='utf-8') as f:
				reader = csv.DictReader(f)
				for row in reader:
					cpu_name = row.get('cpu_name', '').strip()
					single_core = row.get('single_core', '').strip()
					multi_core = row.get('multi_core', '').strip()
					if not cpu_name:
						continue
					key = (cpu_name.lower(), single_core, multi_core)
					if key in seen:
						continue
					seen.add(key)
					cpus.append(
						{
							'cpu_name': cpu_name,
							'single_core': single_core,
							'multi_core': multi_core,
						}
					)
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
	"""
	Ask LLM to normalize CPU name to canonical form for filtering.
	
	Role: You are a CPU name normalization expert. Your job is to take informal,
	incomplete, or misspelled CPU names and convert them into a standardized canonical
	form that matches how CPUs are officially named in benchmark databases.
	"""
	prompt = f"""
You are a CPU name normalization expert. Your role: Convert informal CPU name inputs into official canonical CPU names used in benchmarks.
Input: {user_input}

Goal: Output a standardized CPU name that can be searched in benchmark databases.

Output Rules:
- Output ONLY the canonical CPU name in plain text format.
- NO markdown, code fences, or extra quotes.
- Keep ONLY the most identifying model/generation parts.
- PRESERVE all numbers exactly as they are (numbers are critical for matching).
- Use official naming conventions:
  * Intel: format like "i5-12400", "xeon e5-2680"
  * AMD: format like "ryzen 5 5600x", "ryzen 9 7950x"
  * ARM/Other: format like "snapdragon 888"
- If user input is incomplete or lacks details, reconstruct what you can from the information given.
- PRIORITIZE numbers and model letters - they are the key identifiers.
- REMOVE generic/unnecessary words: "processor", "cpu", "benchmark", "desktop", "laptop", "gen", "generation".

Examples:
- "core i five 12th gen" -> "i5-12400"
- "ryzen seven 5700" -> "ryzen 7 5700"
- "xeon dual core" -> "xeon"
"""
	response: ChatResponse = chat(
		model='nikosvolos2003/hardware-extractor-tuned-ministral:latest',
		messages=[
      		{'role': 'system','content' : "You are a CPU name normalization expert. Your role: Convert informal CPU name inputs into official canonical CPU names used in benchmarks."},
			{'role': 'user','content': prompt}
		]
	)
	print(response.message.content)
	return _strip_code_fences(response.message.content)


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

def get_live_input(source):
	"""Read input, normalize with LLM, then filter by normalized query only."""
	cpus = load_cpu_list(_get_csv_paths_for_source(source))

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
	"""Convert filtered CPU list back to CSV string format."""
	if not filtered_cpus:
		return "cpu_name,single_core,multi_core\n"

	csv_content = "cpu_name,single_core,multi_core\n"
	for cpu in filtered_cpus:
		csv_content += f"{cpu['cpu_name']},{cpu['single_core']},{cpu['multi_core']}\n"
	return csv_content


def query_ollama_for_score(cpu_name, normalized_query, filtered_csv):
	"""
	Query LLM to find the best matching CPU and its score from filtered results.
	
	Role: You are a CPU benchmark matcher. Given filtered CPU candidates and a user's
	CPU name query, you must intelligently identify which CPU the user meant and retrieve
	its benchmark scores, even if the exact model isn't present.
	"""
	prompt = f"""
Context:
- User asked for: '{cpu_name}'
- Normalized search key: '{normalized_query}'
- Trusted benchmark database (filtered to top candidates):
{filtered_csv}

Your task:
1. Find the CPU in the list that best matches what the user was asking for
2. Return ONLY valid data from the benchmark list (do not make up scores)
3. If exact match exists, use it
4. If exact match doesn't exist:
   - Pick the closest CPU prioritizing being at least in the same generation and the closest in model number.
   - Example: User asks for "i5-12450" but you only have "i5-12400" → i5-12400 is acceptable (same generation)
   - Example: User asks for "ryzen 7" but you have "ryzen 5" and "ryzen 9" → pick whichever is closer to typical ryzen 7
5. If multiple similar options exist, prefer:
   - Same generation (newer is better if tied)
   - Closer performance tier
   - Most similar core/thread count
6. Only use score of -1 if you cannot reasonably match the user's request to ANY CPU in the list

Output format (ONLY valid JSON, no markdown, no explanation):
"""
	prompt += """{comment: (brief explanation of why you selected this CPU - max 1 sentence),
				  single_core: (single-core score from benchmark list),
				  multi_core: (multi-core score from benchmark list)}"""
	try:
		response: ChatResponse = chat(
			model='nikosvolos2003/hardware-extractor-tuned-ministral:latest',
			messages=[
				{'role': 'system','content': "You are a CPU benchmark database matcher expert. You are in charge of understanding what cpu the user means he has and then find it from a cpu list and provide the score. You pick the closest in generation cpu if the one is not inside the list provided"},
				{'role': 'user','content': prompt}
			]
		)
		return response.message.content
	except Exception as e:
		return f"Error querying LLM: {e}"


def main():
	"""Single-run minimal CLI."""
	try:
		source = _parse_source_selection(sys.argv)
		cpu_name, normalized_query, filtered_cpus = get_live_input(source)
		if not cpu_name:
			return

		if not filtered_cpus:
			print('{"comment":"no candidate CPUs found","score":-1}')
			return

		filtered_csv = convert_filtered_to_csv(filtered_cpus)
		print(filtered_csv)
		result = query_ollama_for_score(cpu_name, normalized_query, filtered_csv)
		print(result)
	except Exception as e:
		print(f"Error: {e}", file=sys.stderr)


if __name__ == "__main__":
	main()
