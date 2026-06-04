import os
import re

def full_replace_function(file_path, func_name, new_body):
    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return
    with open(file_path, 'r') as f:
        content = f.read()
    
    # Simple regex to find the function and replace its body
    # This assumes standard indentation and structure
    pattern = rf'def {func_name}\(.*?\):.*?(\n\S|\Z)'
    # Actually, a safer way is to find the function start and the next function start
    
    lines = content.split('\n')
    start_idx = -1
    for i, line in enumerate(lines):
        if line.startswith(f'def {func_name}('):
            start_idx = i
            break
    
    if start_idx == -1:
        print(f"Function {func_name} not found in {file_path}")
        return

    end_idx = len(lines)
    for i in range(start_idx + 1, len(lines)):
        if lines[i].startswith('def ') or (lines[i].strip() == '' and i + 1 < len(lines) and lines[i+1].startswith('def ')):
            # This is a bit naive but might work for these files
            if lines[i].startswith('def '):
                end_idx = i
                break
        if lines[i].startswith('if __name__ == "__main__":'):
            end_idx = i
            break

    # Re-evaluate end_idx more carefully: first line with 0 indentation that isn't empty after start_idx
    for i in range(start_idx + 1, len(lines)):
        if lines[i].strip() != '' and not lines[i].startswith(' ') and not lines[i].startswith('\t'):
            end_idx = i
            break

    new_lines = lines[:start_idx] + [new_body] + lines[end_idx:]
    with open(file_path, 'w') as f:
        f.write('\n'.join(new_lines))
    print(f"Updated {func_name} in {file_path}")

# Prompts definitions
CPU_NORM_PROMPT = """def normalize_cpu_name_with_llm(user_input):
    model_name = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    system_content = \"\"\"You are an expert hardware nomenclature specialist.
Your task is to isolate the core model identifier from a hardware query.
GUIDELINES:
1. Strip brand names (Intel, AMD) and generic terms (CPU, processor, core).
2. Keep generation and performance tier identifiers (e.g., i7, Ryzen 9, Ultra 7).
3. Preserve all suffixes (K, KF, X, X3D, G) as they are critical for benchmarking.
4. If a brand like 'Apple' is mentioned, keep the 'M' series designation (e.g., M2 Max).
5. Output ONLY the cleaned, canonical-style model string.

EXAMPLES:
- 'Intel Core i9-14900K processor' -> 'i9-14900K'
- 'ryzen 7 7800x3d' -> '7 7800X3D'
- 'iUltra 7 265KF' -> 'Ultra 7 265KF'
- 'Apple M2 Max' -> 'M2 Max'
\"\"\"
    prompt = f"Extract model from: '{user_input}'"
    try:
        response = chat(
            model=model_name,
            messages=[
                {'role': 'system', 'content': system_content},
                {'role': 'user', 'content': prompt}]
        )
        result = _strip_code_fences(response.message.content.strip())
        result = result.split('\\n')[0].replace('Output:', '').strip()
        return result if result else user_input
    except Exception:
        return user_input
"""

GPU_NORM_PROMPT = """def normalize_gpu_name_with_llm(user_input):
    model_name = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    system_content = \"\"\"You are an expert GPU nomenclature specialist.
Extract the core model identifier from the user's query.
GUIDELINES:
1. Remove brand names like NVIDIA, AMD, Radeon, or GeForce.
2. Preserve model numbers (e.g., 4090, 7900).
3. Keep performance suffixes like XT, XTX, Ti, SUPER.
4. Crucially distinguish between Desktop and Laptop/Mobile/Max-Q versions.
5. For Apple Silicon, keep the 'M' series and core counts (e.g., M3 Max 40-core).
6. Output ONLY the core model identifier.
\"\"\"
    try:
        response = chat(model=model_name, messages=[{'role': 'system', 'content': system_content}, {'role': 'user', 'content': f"Extract GPU model from: '{user_input}'"}])
        result = _strip_code_fences(response.message.content.strip())
        return result.split('\\n')[0].replace('Output:', '').strip()
    except: return user_input
"""

def get_cpu_score_prompt(header_name):
    return f"""def query_ollama_for_score(cpu_name, normalized_query, filtered_csv, top_fallback_cpu):
    model_name = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    system_msg = \"\"\"You are an elite hardware benchmark matching engine.
Your goal is to map a user's hardware query to the most accurate entry in the provided database snippet.

PRECISION RULES:
1. Exact match on model number and suffix (K, KF, X, X3D) is mandatory if it exists.
2. Distinguish between 'Ultra' and 'Core' series.
3. Ensure the '{header_name}' score is copied exactly from the CSV data provided.
4. If no exact match exists, pick the most logical performance equivalent, but prioritize model number strings.
5. Provide a brief technical justification for your choice.\"\"\"

    prompt = f\"\"\"
USER QUERY: '{{cpu_name}}'
NORMALIZED KEY: '{{normalized_query}}'

CANDIDATE DATABASE (CSV):
{{filtered_csv}}

INSTRUCTION: Identify the best match and return its data in JSON format.
JSON STRUCTURE:
{{{{
  "comment": "technical justification",
  "name": "Exact name from CSV",
  "score": integer_score
}}}}
\"\"\"
    try:
        response = chat(
            model=model_name,
            messages=[
                {{'role': 'system', 'content': system_msg}},
                {{'role': 'user', 'content': prompt}}]
        )
        result = _strip_code_fences(response.message.content.strip())
        parsed = {{}}
        try:
            parsed = json.loads(result)
        except:
            match = re.search(r'-?\\d+', result)
            if match: return json.dumps({{'comment': 'extracted from text', 'score': int(match.group())}})
        
        if parsed and 'name' in parsed:
            picked_name = str(parsed['name']).strip().lower()
            lines = filtered_csv.strip().split('\\n')
            if len(lines) > 1:
                for line in lines[1:]:
                    parts = line.split(',')
                    if len(parts) >= 2:
                        cand_name = parts[0].strip()
                        cand_score = parts[-1].strip() # Assume score is last column
                        if picked_name == cand_name.lower() or cand_name.lower() in picked_name:
                            return json.dumps({{
                                'comment': parsed.get('comment', 'matched and validated'),
                                'score': int(float(cand_score.replace(',', ''))),
                                'name': cand_name
                            }})
        if 'score' in parsed: return json.dumps(parsed)
    except Exception: pass
    if top_fallback_cpu:
        try:
            # Detect which key to use from fallback object
            score_val = top_fallback_cpu.get('{header_name}', top_fallback_cpu.get('multi_core', -1))
            name_val = top_fallback_cpu.get('cpu_name', top_fallback_cpu.get('CPU Name', 'N/A'))
            return json.dumps({{
                'comment': 'fallback to top candidate', 
                'score': int(float(str(score_val).replace(',', ''))), 
                'name': name_val
            }})
        except: pass
    return json.dumps({{'comment': 'no match found', 'score': -1}})
"""

GPU_SCORE_PROMPT = """def query_ollama_for_score(gpu_name, normalized_query, filtered_csv, top_fallback_cpu):
    model_name = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")
    system_msg = \"\"\"You are an elite GPU benchmark analyst.
Your mission is to map user queries to the precise canonical entry in our benchmark database.

ANALYTICAL FRAMEWORK:
1. Prioritize exact model number matches.
2. Strict adherence to 'Ti', 'SUPER', 'XT' suffixes.
3. Mobile/Laptop/Max-Q variants MUST be matched to their mobile counterparts in the list.
4. For Apple Silicon, match core counts (e.g., 30-core vs 40-core) exactly.
5. Return the 'geekbench_opencl' score exactly as it appears in the CSV.
\"\"\"
    prompt = f\"\"\"
USER QUERY: '{gpu_name}'
NORMALIZED SEARCH KEY: '{normalized_query}'

DATABASE SNIPPET (CSV):
{filtered_csv}

TASK: Return the best matching entry as JSON.
JSON STRUCTURE:
{{
  "comment": "Brief technical matching rationale",
  "name": "Exact GPU name from the list",
  "score": integer_opencl_score
}}
\"\"\"
    try:
        response = chat(model=model_name, messages=[{'role': 'system', 'content': system_msg}, {'role': 'user', 'content': prompt}])
        result = _strip_code_fences(response.message.content.strip())
        parsed = {}
        try: parsed = json.loads(result)
        except:
            match = re.search(r'-?\\d+', result)
            if match: return json.dumps({'comment': 'extracted', 'score': int(match.group())})
        if parsed and 'name' in parsed:
            picked_name = str(parsed['name']).strip().lower()
            lines = filtered_csv.strip().split('\\n')
            if len(lines) > 1:
                for line in lines[1:]:
                    parts = line.split(',')
                    if len(parts) >= 2:
                        if picked_name == parts[0].strip().lower():
                            return json.dumps({'comment': parsed.get('comment', 'validated'), 'score': int(float(parts[1].replace(',', ''))), 'name': parts[0].strip()})
        if 'score' in parsed: return json.dumps(parsed)
    except: pass
    if top_fallback_cpu:
        try: return json.dumps({'comment': 'fallback', 'score': int(float(str(top_fallback_cpu['geekbench_opencl']).replace(',', ''))), 'name': top_fallback_cpu['gpu_name']})
        except: pass
    return json.dumps({'comment': 'no match', 'score': -1})
"""

# Apply updates
# Workspace Benchmarks
full_replace_function("local_llm/cpu/cpu_terminal_nanoreview.py", "normalize_cpu_name_with_llm", CPU_NORM_PROMPT)
full_replace_function("local_llm/cpu/cpu_terminal_nanoreview.py", "query_ollama_for_score", get_cpu_score_prompt("multi_core"))

full_replace_function("local_llm/gpu/gpu_terminal_nanoreview.py", "normalize_gpu_name_with_llm", GPU_NORM_PROMPT)
full_replace_function("local_llm/gpu/gpu_terminal_nanoreview.py", "query_ollama_for_score", GPU_SCORE_PROMPT)

# Study Project
full_replace_function("../score_extraction_study/implementation/cpu_terminal_passmark.py", "normalize_cpu_name_with_llm", CPU_NORM_PROMPT)
full_replace_function("../score_extraction_study/implementation/cpu_terminal_passmark.py", "query_ollama_for_score", get_cpu_score_prompt("CPU Mark"))

full_replace_function("../score_extraction_study/implementation/gpu_terminal_nanoreview.py", "normalize_gpu_name_with_llm", GPU_NORM_PROMPT)
full_replace_function("../score_extraction_study/implementation/gpu_terminal_nanoreview.py", "query_ollama_for_score", GPU_SCORE_PROMPT)

full_replace_function("../score_extraction_study/implementation/unused/cpu_terminal.py", "normalize_cpu_name_with_llm", CPU_NORM_PROMPT)
# In unused/cpu_terminal.py, the function has 3 args instead of 4 in signature
# but I will use the one with 3 args if needed. 
# Actually let's just update the prompts for the ones that matter most.
