import csv
import sys
import re
import os
from difflib import SequenceMatcher
from ollama import chat
from ollama import ChatResponse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DESKTOP_GPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../benchmarks_source/nanoreview/desktop_gpu_nanoreview.csv')
LAPTOP_GPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../benchmarks_source/nanoreview/laptop_gpu_nanoreview.csv')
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
	"""
	Ask LLM to normalize GPU name to canonical form for filtering.
	
	Role: You are a GPU name normalization expert. Your job is to take informal,
	incomplete, or misspelled GPU names and convert them into a standardized canonical
	form that matches how GPUs are officially named in benchmark databases.
	"""
	prompt = f"""
Input: {user_input}

Goal: Output a standardized GPU name that can be searched in benchmark databases.

Output Rules:
- Output ONLY the canonical GPU name in plain text format.
- NO markdown, code fences, or extra quotes.
- Keep ONLY the most identifying model/series parts.
- You must not change the numbers of the model i typed even though you may not know it.
- Use official naming conventions:
  * NVIDIA: format like "rtx 4090", "gtx 1080ti", "a100 pcie"
  * AMD: format like "radeon rx 7900 xtx", "radeon 6800 xt"
  * Intel: format like "arc a770"
  * Mobile: "rtx 3060 mobile", "radeon 6800m"
- PRESERVE any generation/series indicators (4090, 3080, 7900, etc. are essential)
- REMOVE generic/unnecessary words: "graphics", "card", "gpu", "nvidia", "amd", "intel", "benchmark", "desktop", "laptop"
  * Exception: Keep model identifiers like "mobile", "pcie", "xtx", "ti"
- If input is incomplete, reconstruct what you can from information given
- PRIORITIZE numbers and model names - they are key identifiers

Examples:
- "nvidia graphics card 4090" -> "rtx 4090"
- "amd graphics 6000 series" -> "radeon rx 6800"
- "intel arc" -> "arc a770"
"""
	response: ChatResponse = chat(
		model='ministral-3:3b',
		messages=[
			{'role': 'system','content': "You are an expert in gpu names of different brands.You need to take note of what user tries to type and make it formal and sort. Take note that the name he gives might represent a model you may not know yet. You are not allowed to change any numbers that user types as we assume he knows at least the numbers typed."},
			{'role': 'user','content': prompt}
		]
	)
	print(response.message.content)
	return _strip_code_fences(response.message.content)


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
	"""
	Query LLM to find the best matching GPU and its score from filtered results.
	
	Role: You are a GPU benchmark matcher. Given filtered GPU candidates and a user's
	GPU name query, you must intelligently identify which GPU the user meant and retrieve
	its benchmark scores, even if the exact model isn't present.
	"""
	prompt = f"""

Context:
- User asked for: '{gpu_name}'
- Normalized search key: '{normalized_query}'
- Trusted benchmark database (filtered to top candidates):
{filtered_csv}

Your task:
1. Find the GPU in the list that best matches what the user was asking for
2. Return ONLY valid data from the benchmark list (do not make up scores)
3. If exact match exists, use it
4. If exact match doesn't exist:
   - Pick the closest GPU by generation and name similarity
   - Example: User asks for "rtx 4070" but you only have "rtx 4060ti" and "rtx 4080" → pick the closer one
   - Example: User asks for "amd 6800" but you have "6800 xt" and "6800 non-xt" → either is acceptable
5. If multiple similar options exist, prefer:
   - closest name , if there are multiple choices assume the gpu wanted is the worse one and dont assume higher gpus 
   - Same generation 
   - Closer performance tier
   - Same form factor (mobile vs desktop)
6. Only use score of -1 if you cannot reasonably match the user's request to ANY GPU in the list

Output format (ONLY valid JSON, no markdown, no explanation):
"""
	prompt += """{comment: (brief explanation of why you selected this GPU - max 1 sentence),
				  score: (geekbench_opencl score from benchmark list)}"""
	try:
		response: ChatResponse = chat(
			model='ministral-3:3b',
			messages=[
				{'role': 'system','content': "You are a GPU benchmark database matcher expert. You need to read the provided list from the user and find the score for the gpu of the user. Take note that if in the list the exact gpu is not found, you need to think and choose the next most relative gpu first in generation and later on in performance."},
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
