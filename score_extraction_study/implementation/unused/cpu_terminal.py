import csv
import sys
import re
import os
from difflib import SequenceMatcher
from ollama import chat
from ollama import ChatResponse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DESKTOP_CPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../../../score_extraction_benchmarks/benchmarks_source/nanoreview/desktop_cpu_nanoreview.csv')
LAPTOP_CPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../../../score_extraction_benchmarks/benchmarks_source/nanoreview/laptop_processors_nanoreview.csv')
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


def _normalize_cpu_text(text):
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
		model='ministral-3:3b',
		messages=[
      		{'role': 'system','content' : "You are a CPU name normalization expert. Your role: Convert informal CPU name inputs into official canonical CPU names used in benchmarks."},
			{'role': 'user','content': prompt}
		]
	)
	print(response.message.content)
	return _strip_code_fences(response.message.content)


def _score_cpu_match(query_text, query_tokens, cpu_name):
	"""
	Score how well a CPU name matches the normalized query.
	
	Filtering Strategy:
	1. Exact match: Query text perfectly matches CPU name (score: 300)
	   - E.g., "i5-12400" matches "Intel Core i5-12400"
	2. Substring match: Query is contained within CPU name (score: 120)
	   - E.g., "i5" in "Intel Core i5-12400"
	3. Token matching: Individual words from query match CPU tokens (score: 40)
	   - E.g., tokens ["i5", "12400"] individually found
	4. Prefix matching: Query token starts a CPU token (score: 22)
	   - E.g., "i5" starts "i5-12400"
	5. Substring token matching: Query token is within a CPU token (score: 12)
	   - E.g., "i5" within "intel-i5-core"
	6. Sequence similarity: Fuzzy matching using SequenceMatcher (score: up to 60)
	   - Handles typos and partial matches
	
	If no matches found at all, returns 0 (CPU is filtered out).
	"""
	name_text = _normalize_cpu_text(cpu_name)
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
	# Substring match: query is contained in CPU name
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

		# Prefix match: token starts a CPU name token
		matched_prefix = any(name_token.startswith(token) for name_token in name_tokens)
		if matched_prefix:
			score += 22
			matched = True
			continue

		# Substring match within token: e.g., "i5" in "i5-12400"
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


def filter_cpus(cpus, normalized_query):
	"""
	Filter CPUs using the normalized query produced by LLM.
	
	Filtering Pipeline:
	1. LLM normalizes raw user input to canonical form (e.g., "core i five" -> "i5-12400")
	2. System normalizes both query and CPU names (lowercase, remove special chars, split into tokens)
	3. Scoring phase: Each CPU gets a score based on query match quality:
	   - Score > 0: CPU matches query in some way
	   - Score = 0: CPU is completely unrelated, filtered out
	4. Sorting: CPUs ranked by:
	   - Primary: Highest score (best matches first)
	   - Secondary: Shortest name (exact matches preferred)
	   - Tertiary: Alphabetical (stable ordering)
	5. Return top MAX_CANDIDATES_TO_LLM (10) CPUs to LLM for final selection
	
	Example:
	- User input: "i5 laptop dual core"
	- LLM output: "i5-12400" (normalized)
	- Scoring: Find all CPUs containing "i5" or "12400"
	- Sort: Perfect matches (score 300+) before partial matches (score 12-40)
	- Return: Top 10 CPUs to LLM for final decision
	"""
	if not normalized_query:
		return []

	# Normalize the LLM-provided query to match CPU normalization
	query_text = _normalize_cpu_text(normalized_query)
	query_tokens = query_text.split()
	if not query_tokens:
		return []

	# Score all CPUs against normalized query
	scored_cpus = []
	for cpu in cpus:
		cpu_name = cpu['cpu_name']
		score = _score_cpu_match(query_text, query_tokens, cpu_name)
		if score > 0:  # Only keep CPUs with meaningful matches
			scored_cpus.append((score, cpu))

	# Sort by: score (descending), name length (ascending), then alphabetically
	scored_cpus.sort(key=lambda item: (-item[0], len(item[1]['cpu_name']), item[1]['cpu_name']))
	# Keep only top candidates to avoid overwhelming the LLM
	top_cpus = [cpu for _, cpu in scored_cpus[:MAX_CANDIDATES_TO_LLM]]

	return top_cpus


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
			model='ministral-3:3b',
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
