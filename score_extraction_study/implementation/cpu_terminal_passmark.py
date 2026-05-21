import csv
import sys
import re
import json
import os
from difflib import SequenceMatcher
from ollama import chat
from ollama import ChatResponse

# Force CPU usage for this study
os.environ["CUDA_VISIBLE_DEVICES"] = ""

# Path to the CPU list CSV
CPU_CSV_PATH = '../benchmarks_source/passmark/cpu_benchmark_list.csv'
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
    """
    Ask LLM to normalize CPU name to canonical form for filtering.
    Minimal prompt for weak models.
    """
    prompt = f"Convert this to a CPU model name and not alter the numbers as you must assume the user typed it correct (no explanation, just the model): {user_input}"
    try:
        response: ChatResponse = chat(
            model='ministral-3:3b',
            messages=[
                {'role': 'system', 'content': "You are a Cpu name specialist and your role is to normalize the user's input and fix any error they may have(keep numbers the same as it might be a model you may not be informed yet)."},
                {'role': 'user', 'content': prompt}]
        )
        result = _strip_code_fences(response.message.content.strip())
        return result if result else user_input
    except Exception:
        return user_input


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
    5. Return top MAX_CANDIDATES_TO_LLM (300) CPUs to LLM for final selection
    
    Example:
    - User input: "i5 12th gen dual core"
    - LLM output: "i5-12400" (normalized)
    - Scoring: Find all CPUs containing "i5" or "12400"
    - Sort: Perfect matches (score 300+) before partial matches (score 12-40)
    - Return: Top 300 CPUs to LLM for final decision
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
        cpu_name = cpu['CPU Name']
        score = _score_cpu_match(query_text, query_tokens, cpu_name)
        if score > 0:  # Only keep CPUs with meaningful matches
            scored_cpus.append((score, cpu))

    # Sort by: score (descending), name length (ascending), then alphabetically
    scored_cpus.sort(key=lambda item: (-item[0], len(item[1]['CPU Name']), item[1]['CPU Name']))
    # Keep only top candidates to avoid overwhelming the LLM
    top_cpus = [cpu for _, cpu in scored_cpus[:MAX_CANDIDATES_TO_LLM]]
    return top_cpus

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
    """
    Query LLM to find the best matching CPU and its score from filtered results.
    If LLM fails, fallback to top filtered candidate.
    """
    prompt = f"""
Find the benchmark score for the exact CPU or the closest one for: '{cpu_name}'.Please pick the closest one to the name that the user typed. Dont make logical jumps, and pick the closest model name. Please choose according to name similarity.
Use ONLY the list below. Return ONLY valid JSON with a single score:
{{"comment":"<short reason>","score":<CPU Mark number>}}

Candidates:
{filtered_csv}
"""
    try:
        response: ChatResponse = chat(
            model='ministral-3:3b',
            messages=[
                {'role': 'system', 'content':"You are a CPU benchmark specialist and your job is to help user with finding their's cpu score from the provided list"},
                {'role': 'user', 'content': prompt}]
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
    except Exception:
        pass
    
    # Ultimate fallback: use top filtered candidate
    if top_fallback_cpu:
        return json.dumps({
            'comment': 'fallback to top candidate',
            'score': int(top_fallback_cpu['CPU Mark']) if top_fallback_cpu['CPU Mark'].isdigit() else -1
        })
    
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
