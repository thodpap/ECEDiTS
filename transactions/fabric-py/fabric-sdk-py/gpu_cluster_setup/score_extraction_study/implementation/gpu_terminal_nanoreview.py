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


def _normalize_gpu_text(text):
	text = text.lower()
	text = text.split('@', 1)[0]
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
	"""
	Score how well a GPU name matches the normalized query.
	
	Filtering Strategy:
	1. Exact match: Query text perfectly matches GPU name (score: 300)
	   - E.g., "rtx 4090" matches "NVIDIA RTX 4090"
	2. Substring match: Query is contained within GPU name (score: 120)
	   - E.g., "rtx" in "NVIDIA RTX 4090"
	3. Token matching: Individual words from query match GPU tokens (score: 40)
	   - E.g., tokens ["rtx", "4090"] individually found
	4. Prefix matching: Query token starts a GPU token (score: 22)
	   - E.g., "rtx" starts "rtx-4090"
	5. Substring token matching: Query token is within a GPU token (score: 12)
	   - E.g., "rtx" within "nvidia-rtx-gpu"
	6. Sequence similarity: Fuzzy matching using SequenceMatcher (score: up to 60)
	   - Handles typos and partial matches
	
	If no matches found at all, returns 0 (GPU is filtered out).
	"""
	name_text = _normalize_gpu_text(gpu_name)
	if not name_text:
		return 0

	name_tokens = name_text.split()
	name_token_set = set(name_tokens)
	score = 0.0
	matched = False

	# Exact match: highest priority
	if query_text == name_text:
		score += 300
		matched = True
	# Substring match: query is contained in GPU name
	if query_text and query_text in name_text:
		score += 120
		matched = True

	# Token-by-token matching: individual words from query
	for token in query_tokens:
		# Exact token match
		if token in name_token_set:
			score += 40
			matched = True
			continue

		# Prefix match: token starts a GPU name token
		matched_prefix = any(name_token.startswith(token) for name_token in name_tokens)
		if matched_prefix:
			score += 22
			matched = True
			continue

		# Substring match within token: e.g., "rtx" in "rtx-4090"
		matched_substring = any(token in name_token for name_token in name_tokens)
		if matched_substring:
			score += 12
			matched = True

	# Fuzzy similarity: handles typos and partial matches
	similarity = SequenceMatcher(None, query_text, name_text).ratio()
	score += similarity * 60

	if not matched:
		return 0

	return score


def filter_gpus(gpus, normalized_query):
	"""
	Filter GPUs using the normalized query produced by LLM.
	
	Filtering Pipeline:
	1. LLM normalizes raw user input to canonical form (e.g., "nvidia 4090" -> "rtx 4090")
	2. System normalizes both query and GPU names (lowercase, remove special chars, split into tokens)
	3. Scoring phase: Each GPU gets a score based on query match quality:
	   - Score > 0: GPU matches query in some way
	   - Score = 0: GPU is completely unrelated, filtered out
	4. Sorting: GPUs ranked by:
	   - Primary: Highest score (best matches first)
	   - Secondary: Shortest name (exact matches preferred)
	   - Tertiary: Alphabetical (stable ordering)
	5. Return top MAX_CANDIDATES_TO_LLM (100) GPUs to LLM for final selection
	
	Example:
	- User input: "nvidia graphics card 4000 series"
	- LLM output: "rtx 4090" (normalized)
	- Scoring: Find all GPUs containing "rtx" or "4090"
	- Sort: Perfect matches (score 300+) before partial matches (score 12-40)
	- Return: Top 100 GPUs to LLM for final decision
	"""
	if not normalized_query:
		return []

	# Normalize the LLM-provided query to match GPU normalization
	query_text = _normalize_gpu_text(normalized_query)
	query_tokens = query_text.split()
	if not query_tokens:
		return []

	# Score all GPUs against normalized query
	scored_gpus = []
	for gpu in gpus:
		gpu_name = gpu['gpu_name']
		score = _score_gpu_match(query_text, query_tokens, gpu_name)
		if score > 0:  # Only keep GPUs with meaningful matches
			scored_gpus.append((score, gpu))

	# Sort by: score (descending), name length (ascending), then alphabetically
	scored_gpus.sort(key=lambda item: (-item[0], len(item[1]['gpu_name']), item[1]['gpu_name']))
	# Keep only top candidates to avoid overwhelming the LLM
	top_gpus = [gpu for _, gpu in scored_gpus[:MAX_CANDIDATES_TO_LLM]]
	return top_gpus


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
    model_name = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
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