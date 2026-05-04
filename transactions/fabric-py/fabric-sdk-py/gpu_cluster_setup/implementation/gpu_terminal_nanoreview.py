import csv
import sys
import re
import os
import json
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
	"""
	model_name = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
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
	try:
		print(f"🤖 [Ollama] Normalizing GPU name using {model_name}...", file=sys.stderr)
		response: ChatResponse = chat(
			model=model_name,
			messages=[
				{'role': 'system','content': "You are an expert in gpu names of different brands.You need to take note of what user tries to type and make it formal and sort. Take note that the name he gives might represent a model you may not know yet. You are not allowed to change any numbers that user types as we assume he knows at least the numbers typed."},
				{'role': 'user','content': prompt}
			]
		)
		result = _strip_code_fences(response.message.content)
		print(f"✅ [Ollama] Normalized to: {result}", file=sys.stderr)
		return result
	except Exception as e:
		print(f"⚠️ [Ollama] Normalization failed: {e}", file=sys.stderr)
		return user_input


def _score_gpu_match(query_text, query_tokens, gpu_name):
	"""
	Score how well a GPU name matches the normalized query.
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


def query_ollama_for_score(gpu_name, normalized_query, filtered_csv, top_fallback_gpu):
	"""
	Query LLM to find the best matching GPU and its score from filtered results.
	If LLM fails, fallback to top filtered candidate.
	"""
	model_name = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
	prompt = f"""
Find the benchmark score for the exact GPU or the closest one for: '{gpu_name}'. Please pick the closest one to the name that the user typed. Dont make logical jumps, and pick the closest model name. Please choose according to name similarity.
Use ONLY the list below. Return ONLY valid JSON with a single score:
{{"comment":"<short reason>","score":<geekbench_opencl number>}}

Candidates:
{filtered_csv}
"""
	try:
		print(f"🤖 [Ollama] Querying score for {gpu_name} using {model_name}...", file=sys.stderr)
		response: ChatResponse = chat(
			model=model_name,
			messages=[
				{'role': 'system','content': "You are a GPU benchmark database matcher expert. You need to read the provided list from the user and find the score for the gpu of the user."},
				{'role': 'user','content': prompt}
			]
		)
		result = _strip_code_fences(response.message.content.strip())
		
		# Try to parse JSON
		try:
			parsed = json.loads(result)
			if isinstance(parsed, dict) and 'score' in parsed:
				return json.dumps({
					'comment': parsed.get('comment', 'matched by LLM'),
					'score': parsed['score']
				})
		except (json.JSONDecodeError, ValueError):
			pass
		
		# Fallback: extract any number from response
		match = re.search(r'-?\d+', result)
		if match:
			return json.dumps({
				'comment': 'score extracted from llm response',
				'score': int(match.group())
			})
	except Exception as e:
		print(f"⚠️ [Ollama] Query failed: {e}", file=sys.stderr)
	
	# Ultimate fallback: use top filtered candidate
	if top_fallback_gpu:
		try:
			score_str = str(top_fallback_gpu['geekbench_opencl']).replace(',', '')
			score_val = int(float(score_str))
			return json.dumps({
				'comment': 'fallback to top candidate',
				'score': score_val
			})
		except:
			pass
	
	return json.dumps({'comment': 'no match found', 'score': -1})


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

		# Print filtered candidates for visibility in logs
		print(f"\n=== Filtered GPU Candidates ({len(filtered_gpus)}) ===", file=sys.stderr)
		for i, gpu in enumerate(filtered_gpus[:20], 1):
			print(f"{i}. {gpu['gpu_name']} | {gpu['geekbench_opencl']}", file=sys.stderr)
		print(file=sys.stderr)

		filtered_csv = convert_filtered_to_csv(filtered_gpus)
		top_fallback = filtered_gpus[0] if filtered_gpus else None
		result = query_ollama_for_score(gpu_name, normalized_query, filtered_csv, top_fallback)
		print(result)
	except Exception as e:
		print(json.dumps({'comment': f'error: {e}', 'score': -1}))


if __name__ == "__main__":
	main()
