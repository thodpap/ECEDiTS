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
    model_name = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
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
    model_name = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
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