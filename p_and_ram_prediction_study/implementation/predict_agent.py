import json
import os
import re
import subprocess
import time
from pathlib import Path
import requests

# Base directory for search path resolution
BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parents[1]

def load_workload_code(workload_name: str) -> str:
    if not workload_name:
        return ""
    
    # Search directories for benchmark workloads
    search_dirs = [
        PROJECT_ROOT / "benchmarks_extractors",
        PROJECT_ROOT / "benchmarks_extractors" / "cpu",
        PROJECT_ROOT / "benchmarks_extractors" / "gpu",
        Path("/home/nikosthedev/Desktop/ECEDiTS/benchmarks_extractors"),
        Path("/home/nikosthedev/Desktop/ECEDiTS/benchmarks_extractors/cpu"),
        Path("/home/nikosthedev/Desktop/ECEDiTS/benchmarks_extractors/gpu"),
    ]
    
    for sd in search_dirs:
        candidate = sd / workload_name
        if candidate.exists() and candidate.is_file():
            try:
                return candidate.read_text(encoding="utf-8")
            except Exception as e:
                print(f"[predict_agent] Error reading {candidate}: {e}")
                
    # Direct fallback search in parent directories
    for parent in [PROJECT_ROOT, PROJECT_ROOT.parent]:
        for path in parent.rglob(workload_name):
            if path.is_file():
                try:
                    return path.read_text(encoding="utf-8")
                except Exception as e:
                    print(f"[predict_agent] Error reading rglob candidate {path}: {e}")
                    
    return ""

def _ensure_local_ollama_runtime(model_name: str, ollama_host: str) -> None:
    env = os.environ.copy()
    env["OLLAMA_HOST"] = ollama_host

    ready = subprocess.run(
        ["ollama", "list"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )

    if ready.returncode != 0:
        print(f"[predict_agent] Ollama server is not running. Starting ollama serve...")
        subprocess.Popen(
            ["ollama", "serve"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        
        # Poll up to 30 seconds for server startup
        for _ in range(30):
            probe = subprocess.run(
                ["ollama", "list"],
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=False,
            )
            if probe.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Ollama server failed to start")

    list_output = subprocess.check_output(["ollama", "list"], env=env, text=True)
    if model_name not in list_output:
        print(f"[predict_agent] Pulling model {model_name}...")
        subprocess.run(["ollama", "pull", model_name], env=env, check=True)

def predict_p_and_ram(workload_name: str) -> tuple[float, float]:
    """
    Analyzes the workload script and predicts:
    1. Parallelizable fraction 'p' (0.0 to 1.0)
    2. Peak memory usage in MB
    """
    if not workload_name:
        print("[predict_agent] No workload name provided. Using default p=0.5, RAM=1024 MB")
        return 0.5, 1024.0
        
    code = load_workload_code(workload_name)
    if not code:
        print(f"[predict_agent] Could not load workload code for {workload_name}. Using default p=0.5, RAM=1024 MB")
        return 0.5, 1024.0

    model_name = os.getenv("OLLAMA_MODEL_P_RAM", "nikosvolos2003/p-and-ram-tuned-ministral:latest")
    ollama_host = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")

    # Ensure Ollama has the model running
    try:
        _ensure_local_ollama_runtime(model_name, ollama_host)
    except Exception as runtime_err:
        print(f"[predict_agent] Ollama initialization check failed: {runtime_err}. Using default p=0.5, RAM=1024 MB")
        return 0.5, 1024.0

    if model_name == "p-and-ram-tuned-ministral":
        system_msg = "You are an expert performance engineer. Analyze the provided Python script source code and predict its parallelizable fraction 'p' (0.0 to 1.0) and peak memory usage 'ram' in MB."
        prompt = f"WORKLOAD CODE:\n```python\n{code}```"
    else:
        system_msg = """You are an expert system performance engineer.
Your task is to analyze a Python script's source code and predict:
1. Its Amdahl's Law parallelizable fraction 'p' (between 0.0 and 1.0) on a target worker node.
2. Its estimated peak RAM/memory usage in megabytes (MB).
Amdahl's Law: Time = Time_client * ((1 - p) + p * (Score_client / Score_worker)).
If the script is highly parallelizable (e.g. uses multiprocessing, threading, or parallel computation libraries over multiple cores), 'p' should be high (0.8 to 0.99).
If the script is strictly single-threaded (e.g. uses a single while/for loop on a single process without libraries that parallelize automatically), 'p' should be low (0.0 to 0.2).
If it has moderate parallelization or is bottlenecked by CPU/IO mix, 'p' should be moderate (0.3 to 0.7).
Analyze the code structure, check if it uses multiple processes/threads or parallel loops, and estimate how much memory/RAM it will load or process.
Output your evaluation ONLY as a valid JSON object matching the schema below. Do not include markdown formatting or code fences outside of the JSON."""

        prompt = f"""WORKLOAD FILE: {workload_name}
WORKLOAD CODE:
```python
{code}
```

INSTRUCTION: Analyze the code and predict the parallelizable fraction 'p' and estimated peak RAM usage in MB.
JSON SCHEMA:
{{
  "p_value": float (0.0 to 1.0),
  "ram_usage_mb": float (estimated memory in MB),
  "reasoning": "string explaining your prediction based on parallel constructs and memory allocations in the code"
}}"""

    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": prompt}
    ]

    response_text = ""
    try:
        from ollama import chat
        response = chat(model=model_name, messages=messages, format="json")
        response_text = response.message.content
    except Exception as e:
        print(f"[predict_agent] Ollama python library failed ({e}). Trying REST call...")
        try:
            url = f"{ollama_host}/api/chat"
            payload = {
                "model": model_name,
                "messages": messages,
                "stream": False,
                "format": "json"
            }
            resp = requests.post(url, json=payload, timeout=90)
            resp.raise_for_status()
            response_text = resp.json()["message"]["content"]
        except Exception as rest_err:
            print(f"[predict_agent] REST query failed: {rest_err}. Using default p=0.5, RAM=1024 MB")
            return 0.5, 1024.0

    try:
        # Strip potential markdown fences
        cleaned = response_text.strip()
        cleaned = re.sub(r"^```(?:json|text)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        
        parsed = json.loads(cleaned)
        
        # Robust parsing supporting both SFT and baseline key names
        p_key = next((k for k in ["p_value", "p"] if k in parsed), None)
        ram_key = next((k for k in ["ram_usage_mb", "ram", "ram_usage"] if k in parsed), None)
        
        if p_key is None or ram_key is None:
            raise KeyError(f"Missing required keys in response: {parsed}")
            
        p = float(parsed[p_key])
        ram_mb = float(parsed[ram_key])
        reasoning = parsed.get("reasoning", "Parsed from fine-tuned response")
        
        p = max(0.0, min(1.0, p))
        ram_mb = max(16.0, ram_mb) # clamp minimal RAM
        print(f"🔮 [predict_agent] Predicted p: {p:.3f} | Predicted RAM: {ram_mb:.1f} MB | Reasoning: {reasoning}")
        return p, ram_mb
    except Exception as parse_err:
        print(f"[predict_agent] JSON parsing failed ({parse_err}). Raw response: {response_text}. Using default p=0.5, RAM=1024 MB")
        return 0.5, 1024.0
