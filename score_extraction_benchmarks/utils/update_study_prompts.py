import os
import re

def update_file(file_path, replacements):
    # Resolve relative paths from the workspace root (parent directory of this utils folder)
    if not os.path.isabs(file_path):
        workspace_root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
        file_path = os.path.join(workspace_root, file_path)
        
    if not os.path.exists(file_path):
        print(f"File not found: {file_path}")
        return
    with open(file_path, 'r') as f:
        content = f.read()
    
    new_content = content
    for old, new in replacements:
        if old in new_content:
            new_content = new_content.replace(old, new)
        else:
            print(f"Warning: String not found in {file_path}")
    
    with open(file_path, 'w') as f:
        f.write(new_content)
    print(f"Updated {file_path}")

# CPU Terminal Passmark
cpu_file = "../score_extraction_study/implementation/cpu_terminal_passmark.py"
cpu_replacements = [
    (
        'def normalize_cpu_name_with_llm(user_input):',
        'def normalize_cpu_name_with_llm(user_input):\n    model_name = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")\n    system_content = """You are an expert hardware nomenclature specialist.\nYour task is to isolate the core model identifier from a hardware query.\nGUIDELINES:\n1. Strip brand names (Intel, AMD) and generic terms (CPU, processor, core).\n2. Keep generation and performance tier identifiers (e.g., i7, Ryzen 9, Ultra 7).\n3. Preserve all suffixes (K, KF, X, X3D, G) as they are critical for benchmarking.\n4. If a brand like \'Apple\' is mentioned, keep the \'M\' series designation (e.g., M2 Max).\n5. Output ONLY the cleaned, canonical-style model string.\n\nEXAMPLES:\n- \'Intel Core i9-14900K processor\' -> \'i9-14900K\'\n- \'ryzen 7 7800x3d\' -> \'7 7800X3D\'\n- \'iUltra 7 265KF\' -> \'Ultra 7 265KF\'\n- \'Apple M2 Max\' -> \'M2 Max\'\n"""\n    prompt = f"Extract model from: \'{user_input}\'"\n    try:\n        response = chat(\n            model=model_name,\n            messages=[\n                {\'role\': \'system\', \'content\': system_content},\n                {\'role\': \'user\', \'content\': prompt}]\n        )\n        result = _strip_code_fences(response.message.content.strip())\n        result = result.split(\'\\n\')[0].replace(\'Output:\', \'\').strip()\n        return result if result else user_input\n    except Exception:\n        return user_input\n\ndef _old_normalize_cpu_name_with_llm(user_input):'
    ),
    (
        'def query_ollama_for_score(cpu_name, normalized_query, filtered_csv, top_fallback_cpu):',
        'def query_ollama_for_score(cpu_name, normalized_query, filtered_csv, top_fallback_cpu):\n    model_name = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")\n    system_msg = """You are an elite hardware benchmark matching engine.\nYour goal is to map a user\'s hardware query to the most accurate entry in the provided database snippet.\n\nPRECISION RULES:\n1. Exact match on model number and suffix (K, KF, X, X3D) is mandatory if it exists.\n2. Distinguish between \'Ultra\' and \'Core\' series.\n3. Ensure the \'CPU Mark\' score is copied exactly from the CSV data provided.\n4. If no exact match exists, pick the most logical performance equivalent, but prioritize model number strings.\n5. Provide a brief technical justification for your choice."""\n\n    prompt = f"""\nUSER QUERY: \'{cpu_name}\'\nNORMALIZED KEY: \'{normalized_query}\'\n\nCANDIDATE DATABASE (CSV):\n{filtered_csv}\n\nINSTRUCTION: Identify the best match and return its data in JSON format.\nJSON STRUCTURE:\n{{\n  "comment": "technical justification",\n  "name": "Exact name from CSV",\n  "score": integer_cpu_mark_score\n}}\n"""\n    try:\n        response = chat(\n            model=model_name,\n            messages=[\n                {\'role\': \'system\', \'content\': system_msg},\n                {\'role\': \'user\', \'content\': prompt}]\n        )\n\ndef _old_query_ollama_for_score(cpu_name, normalized_query, filtered_csv, top_fallback_cpu):'
    )
]

# GPU Terminal Nanoreview
gpu_file = "../score_extraction_study/implementation/gpu_terminal_nanoreview.py"
gpu_replacements = [
    (
        'def normalize_gpu_name_with_llm(user_input):',
        'def normalize_gpu_name_with_llm(user_input):\n    model_name = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")\n    system_content = """You are an expert GPU nomenclature specialist.\nExtract the core model identifier from the user\'s query.\nGUIDELINES:\n1. Remove brand names like NVIDIA, AMD, Radeon, or GeForce.\n2. Preserve model numbers (e.g., 4090, 7900).\n3. Keep performance suffixes like XT, XTX, Ti, SUPER.\n4. Crucially distinguish between Desktop and Laptop/Mobile/Max-Q versions.\n5. For Apple Silicon, keep the \'M\' series and core counts (e.g., M3 Max 40-core).\n6. Output ONLY the core model identifier.\n"""\n    try:\n        response = chat(model=model_name, messages=[{\'role\': \'system\', \'content\': system_content}, {\'role\': \'user\', \'content\': f"Extract GPU model from: \'{user_input}\'"}])\n        result = _strip_code_fences(response.message.content.strip())\n        return result.split(\'\\n\')[0].replace(\'Output:\', \'\').strip()\n    except: return user_input\n\ndef _old_normalize_gpu_name_with_llm(user_input):'
    ),
    (
        'def query_ollama_for_score(gpu_name, normalized_query, filtered_csv, top_fallback_cpu):',
        'def query_ollama_for_score(gpu_name, normalized_query, filtered_csv, top_fallback_cpu):\n    model_name = os.getenv("OLLAMA_MODEL", "qwen2.5:7b")\n    system_msg = """You are an elite GPU benchmark analyst.\nYour mission is to map user queries to the precise canonical entry in our benchmark database.\n\nANALYTICAL FRAMEWORK:\n1. Prioritize exact model number matches.\n2. Strict adherence to \'Ti\', \'SUPER\', \'XT\' suffixes.\n3. Mobile/Laptop/Max-Q variants MUST be matched to their mobile counterparts in the list.\n4. For Apple Silicon, match core counts (e.g., 30-core vs 40-core) exactly.\n5. Return the \'geekbench_opencl\' score exactly as it appears in the CSV.\n"""\n    prompt = f"""\nUSER QUERY: \'{gpu_name}\'\nNORMALIZED SEARCH KEY: \'{normalized_query}\'\n\nDATABASE SNIPPET (CSV):\n{filtered_csv}\n\nTASK: Return the best matching entry as JSON.\nJSON STRUCTURE:\n{{\n  "comment": "Brief technical matching rationale",\n  "name": "Exact GPU name from the list",\n  "score": integer_opencl_score\n}}\n"""\n    try:\n        response = chat(model=model_name, messages=[{\'role\': \'system\', \'content\': system_msg}, {\'role\': \'user\', \'content\': prompt}])\n\ndef _old_query_ollama_for_score(gpu_name, normalized_query, filtered_csv, top_fallback_cpu):'
    )
]

if __name__ == "__main__":
    update_file(cpu_file, cpu_replacements)
    update_file(gpu_file, gpu_replacements)
