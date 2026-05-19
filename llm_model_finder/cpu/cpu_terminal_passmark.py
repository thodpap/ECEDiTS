import csv
import sys
import re
import json
import os
from difflib import SequenceMatcher
from ollama import chat
from ollama import ChatResponse

# Path to the CPU list CSV - relative to this script
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CPU_CSV_PATH = os.path.join(SCRIPT_DIR, '../../score_extraction_study/benchmarks_source/passmark/cpu_benchmark_list.csv')
MAX_CANDIDATES_TO_LLM = 10

def load_cpu_list(csv_path):
    """Load CPU list from CSV file"""
    cpus = []
    try:
        if not os.path.exists(csv_path):
             print(f"Error: CSV not found at {csv_path}", file=sys.stderr)
             return []
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                cpus.append(row)
    except Exception as e:
        print(f"Error loading CSV: {e}", file=sys.stderr)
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
    """
    model_name = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
    prompt = f"Convert this to a CPU model name and not alter the numbers as you must assume the user typed it correct (no explanation, just the model): {user_input}"
    try:
        print(f"🤖 [Ollama] Normalizing CPU name using {model_name}...", file=sys.stderr)
        response: ChatResponse = chat(
            model=model_name,
            messages=[
                {'role': 'system', 'content': "You are a Cpu name specialist and your role is to normalize the user's input and fix any error they may have(keep numbers the same as it might be a model you may not be informed yet)."},
                {'role': 'user', 'content': prompt}]
        )
        result = _strip_code_fences(response.message.content.strip())
        print(f"✅ [Ollama] Normalized to: {result}", file=sys.stderr)
        return result if result else user_input
    except Exception as e:
        print(f"⚠️ [Ollama] Normalization failed: {e}", file=sys.stderr)
        return user_input


def _score_cpu_match(query_text, query_tokens, cpu_name):
    """
    Score how well a CPU name matches the normalized query.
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
    if not cpus:
        return "", "", []

    try:
        user_input = input("Enter CPU Model: ").strip()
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
    """
    model_name = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
    prompt = f"""
Find the benchmark score for the exact CPU or the closest one for: '{cpu_name}'.Please pick the closest one to the name that the user typed. Dont make logical jumps, and pick the closest model name. Please choose according to name similarity.
Use ONLY the list below. Return ONLY valid JSON with a single score:
{{"comment":"<short reason>","score":<CPU Mark number>}}

Candidates:
{filtered_csv}
"""
    try:
        print(f"🤖 [Ollama] Querying score for {cpu_name} using {model_name}...", file=sys.stderr)
        response: ChatResponse = chat(
            model=model_name,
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
    except Exception as e:
        print(f"⚠️ [Ollama] Query failed: {e}", file=sys.stderr)
    
    # Ultimate fallback: use top filtered candidate
    if top_fallback_cpu:
        try:
            score_str = str(top_fallback_cpu['CPU Mark']).replace(',', '')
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
        cpu_name, normalized_query, filtered_cpus = get_live_input()
        if not cpu_name:
            return

        if not filtered_cpus:
            print('{"comment":"no candidate CPUs found","score":-1}')
            return

        # Print filtered candidates to stderr
        print(f"\n=== Filtered CPU Candidates ({len(filtered_cpus)}) ===", file=sys.stderr)
        for i, cpu in enumerate(filtered_cpus[:20], 1):
            print(f"{i}. {cpu['CPU Name']} | {cpu['CPU Mark']}", file=sys.stderr)
        print(file=sys.stderr)

        filtered_csv = convert_filtered_to_csv(filtered_cpus)
        top_fallback = filtered_cpus[0] if filtered_cpus else None
        result = query_ollama_for_score(cpu_name, normalized_query, filtered_csv, top_fallback)
        print(result)
    except Exception as e:
        print(json.dumps({'comment': f'error: {e}', 'score': -1}))

if __name__ == "__main__":
    main()
