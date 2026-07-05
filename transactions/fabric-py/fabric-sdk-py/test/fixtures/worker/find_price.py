import importlib.util
import json
import os
import re
import subprocess
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
import torch

from model_test import get_model_bundle


BASE_DIR = Path(__file__).resolve().parent

def _resolve_bench_config():
    cluster_type = os.getenv("CLUSTER_TYPE", "cpu").lower()
    
    # Try local directory first (works in Docker or when running from cluster folder)
    local_bench_dir = BASE_DIR / "benchmarks_source"
    
    if cluster_type == "gpu":
        # GPU Config
        if (local_bench_dir / "nanoreview").exists():
            bench_dir = local_bench_dir / "nanoreview"
        else:
            try:
                # Fallback to project root if running from source (host machine)
                bench_dir = BASE_DIR.parents[3] / "score_extraction_benchmarks" / "benchmarks_source" / "nanoreview"
            except IndexError:
                # Emergency fallback for restricted environments
                bench_dir = Path("/app/benchmarks_source/nanoreview")
                
        terminal_script = BASE_DIR / "implementation" / "gpu_terminal_nanoreview.py"
        csv_files = [bench_dir / "desktop_gpu_nanoreview.csv", bench_dir / "laptop_gpu_nanoreview.csv"]
        html_files = [bench_dir / "desktop_gpu_nanoreview.html", bench_dir / "laptop_gpu_nanoreview.html"]
        extractor_script = bench_dir / "extract_gpu_list.py"
        return "gpu", terminal_script, csv_files, html_files, extractor_script, bench_dir
    else:
        # CPU Config
        if (local_bench_dir / "passmark").exists():
            bench_dir = local_bench_dir / "passmark"
        else:
            try:
                # Fallback to project root if running from source (host machine)
                bench_dir = BASE_DIR.parents[3] / "score_extraction_benchmarks" / "benchmarks_source" / "passmark"
            except IndexError:
                # Emergency fallback for restricted environments
                bench_dir = Path("/app/benchmarks_source/passmark")
                
        terminal_script = BASE_DIR / "implementation" / "cpu_terminal_passmark.py"
        csv_files = [bench_dir / "cpu_benchmark_list.csv"]
        html_files = [bench_dir / "cpu_list.html"]
        extractor_script = bench_dir / "extract_cpu_list.py"
        return "cpu", terminal_script, csv_files, html_files, extractor_script, bench_dir

MODE, TERMINAL_SCRIPT, CSV_FILES, HTML_FILES, EXTRACTOR_SCRIPT, BENCH_DIR = _resolve_bench_config()

OLLAMA_API_URL = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_MODEL_NAME = os.getenv("OLLAMA_MODEL", "nikosvolos2003/hardware-extractor-tuned-ministral:latest")
OLLAMA_READY_TIMEOUT_SECONDS = int(os.getenv("OLLAMA_READY_TIMEOUT_SECONDS", "300"))
MODEL_TIMEOUT_SECONDS = int(os.getenv("MODEL_TIMEOUT_SECONDS", "900"))


def _parse_score(raw_value: str) -> float:
    cleaned = (raw_value or "").replace(",", "").strip()
    if not cleaned:
        return 0.0
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def _strip_code_fences(text: str) -> str:
    cleaned = (text or "").strip()
    cleaned = re.sub(r"^```(?:json|text)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_llm_score(llm_output: str)  -> float:
    payload = _strip_code_fences(llm_output)
    if not payload:
        raise ValueError("LLM returned empty output")

    parsed = json.loads(payload)
    if not isinstance(parsed, dict) or "score" not in parsed:
        raise ValueError("LLM output JSON does not include 'score'")

    score = _parse_score(str(parsed["score"]))
    if score <= 0:
        raise ValueError(f"Invalid score from LLM JSON: {parsed.get('score')}")
    return score


def _parse_score_from_program_output(output: str) -> float:
    text = (output or "").strip()
    if not text:
        raise ValueError(f"{TERMINAL_SCRIPT.name} returned empty output")

    candidates = re.findall(r"\{[\s\S]*?\}", text)
    for raw_json in reversed(candidates):
        try:
            return _parse_llm_score(raw_json)
        except Exception:
            continue

    for line in reversed([ln.strip() for ln in text.splitlines() if ln.strip()]):
        try:
            return _parse_llm_score(line)
        except Exception:
            continue

    raise ValueError(f"Could not parse JSON score from program output: {text[-500:]}")


@lru_cache(maxsize=1)
def _ensure_local_ollama_runtime(model_name: str = None) -> None:
    if model_name is None:
        model_name = OLLAMA_MODEL_NAME

    env = os.environ.copy()
    env["OLLAMA_HOST"] = OLLAMA_API_URL

    ready = subprocess.run(
        ["ollama", "list"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )

    if ready.returncode != 0:
        subprocess.Popen(
            ["ollama", "serve"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        for _ in range(OLLAMA_READY_TIMEOUT_SECONDS):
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
            raise RuntimeError("Local Ollama server did not become ready")

    list_output = subprocess.check_output(["ollama", "list"], env=env, text=True)
    if model_name not in list_output:
        subprocess.run(["ollama", "pull", model_name], env=env, check=True)


def _ensure_score_tables() -> None:
    if all(path.exists() for path in CSV_FILES):
        return

    if not EXTRACTOR_SCRIPT.exists():
        raise FileNotFoundError(f"Missing extractor script: {EXTRACTOR_SCRIPT}")

    spec = importlib.util.spec_from_file_location("extractor_module", EXTRACTOR_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load extractor module")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    if MODE == "gpu":
        if (not all(path.exists() for path in HTML_FILES)) and hasattr(module, "download_all_html_files"):
            try:
                module.download_all_html_files(BENCH_DIR)
            except:
                pass
        for html_file in HTML_FILES:
            if html_file.exists() and hasattr(module, "convert_file"):
                module.convert_file(html_file)
    else:
        html_file = HTML_FILES[0]
        csv_file = CSV_FILES[0]
        if not html_file.exists() and hasattr(module, "download_cpu_list"):
            module.download_cpu_list(html_file)
        if hasattr(module, "extract_cpu_data"):
            module.extract_cpu_data(html_file, csv_file)

    if not any(path.exists() for path in CSV_FILES):
        raise FileNotFoundError(f"Benchmark CSV was not generated: {CSV_FILES}")


def _resolve_with_terminal_program(model_name: str, target_mode: str = None) -> float:
    # 1. Determine target mode and script
    actual_mode = target_mode if target_mode else MODE
    if actual_mode == "gpu":
        script = BASE_DIR / "implementation" / "gpu_terminal_nanoreview.py"
    else:
        script = BASE_DIR / "implementation" / "cpu_terminal_passmark.py"

    if not script.exists():
        # Fallback for when running in subfolders
        script = BASE_DIR / "implementation" / (f"{actual_mode}_terminal_{'nanoreview' if actual_mode=='gpu' else 'passmark'}.py")

    if not script.exists():
         raise RuntimeError(f"Terminal script not found for {actual_mode}")

    _ensure_local_ollama_runtime()
    
    # ensure tables for the ACTUAL mode we are checking
    if actual_mode == MODE:
        _ensure_score_tables()

    env = os.environ.copy()
    env["OLLAMA_HOST"] = OLLAMA_API_URL

    start = time.time()
    args = ["python3", str(script)]
    if actual_mode == "gpu":
        args.append("both")
        
    proc = subprocess.run(
        args,
        input=f"{model_name}\n",
        text=True,
        capture_output=True,
        env=env,
        cwd=str(script.parent),
        check=False,
        timeout=MODEL_TIMEOUT_SECONDS,
    )
    elapsed = time.time() - start

    if proc.returncode != 0:
        raise RuntimeError(
            f"{script.name} failed "
            f"(exit={proc.returncode}): {(proc.stderr or proc.stdout or '').strip()[-600:]}"
        )

    score = _parse_score_from_program_output(proc.stdout)
    print(
        f"[{actual_mode.upper()} score] model='{model_name}' resolved score={score} "
        f"in {elapsed:.2f}s",
        flush=True,
    )
    return score


def find_reference_score(model_name: str)  -> float:
    # Sanitize model name and detect mode from tags
    sanitized_name = model_name
    target_mode = MODE
    
    if sanitized_name.startswith("GPU::"):
        target_mode = "gpu"
        sanitized_name = sanitized_name.replace("GPU::", "", 1)
    elif sanitized_name.startswith("CPU::"):
        target_mode = "cpu"
        sanitized_name = sanitized_name.replace("CPU::", "", 1)
        
    return _resolve_with_terminal_program(sanitized_name, target_mode)


def find_kWH(location: str):
    electricity_prices = {
        "New York": 0.21,
        "Berlin": 0.35,
        "Tokyo": 0.28,
        "Mumbai": 0.10,
        "São Paulo": 0.15,
        "London": 0.30,
        "Sydney": 0.25,
        "Toronto": 0.18,
        "Cape Town": 0.14,
        "Paris": 0.32,
        "Athens": 0.22,
    }
    return electricity_prices.get(location, 0.20)


def get_system_features(total_cores=1, total_memory_mb=1024, num_gpus=0, run_time=3600):
    # Match the NUMERIC_COLS from training exactly:
    # ["num_cores_req", "num_gpus_req", "num_nodes_req", "mem_req", "num_tasks", "run_time"]
    
    # For GPU workloads, ensure num_tasks is at least 1 or core count
    tasks = total_cores if total_cores > 0 else 1
    
    features = {
        "num_cores_req": total_cores,
        "num_gpus_req": num_gpus,
        "num_nodes_req": 1,
        "mem_req": total_memory_mb / 1024.0, # Convert to GB
        "num_tasks": 0,
        "run_time": run_time,
        "shared": 0,
        "priority": 99175,
        "partition": 1,
    }
    return features


def preprocess_input(job_features: dict, bundle: dict) -> torch.Tensor:
    # IMPORTANT: This list must match the order and content of NUMERIC_COLS in training
    numeric_cols = ["num_cores_req", "num_gpus_req", "num_nodes_req", "mem_req", "num_tasks", "run_time"]
    ohe_cols = bundle["ohe_columns"]

    numeric_vals = []
    # Zip will use the means/scales in the order they were saved in the bundle
    for col, mean, scale in zip(numeric_cols, bundle["numeric_means"], bundle["numeric_scales"]):
        val = float(job_features.get(col, 0))
        norm_val = (val - mean) / scale
        numeric_vals.append(norm_val)
        print(f"DEBUG: Feature {col}: raw={val}, mean={mean}, scale={scale} -> normalized={norm_val:.4f}")

    numeric_array = np.array(numeric_vals, dtype=np.float32)

    ohe_vector = np.zeros(len(ohe_cols), dtype=np.float32)
    for i, ohe_col in enumerate(ohe_cols):
        cat, val = ohe_col.split("_", 1)
        # Handle cases like partition=1, priority=99175
        current_val = str(job_features.get(cat))
        if current_val == val:
            ohe_vector[i] = 1.0

    x = np.concatenate([numeric_array, ohe_vector])
    return torch.tensor(x, dtype=torch.float32).unsqueeze(0)


def predict_power(job_features: dict) -> float:
    print(f"DEBUG: [PREDICT] Starting prediction for features: {job_features}")
    import joblib
    try:
        bundle_path = BASE_DIR / "lgbm_system_model.joblib"
        bundle = joblib.load(bundle_path)
        model = bundle["model"]
        num_scaler = bundle["num_scaler"]
        target_scaler = bundle["target_scaler"]
        print("DEBUG: [PREDICT] LightGBM model and bundle loaded successfully.")
    except Exception as e:
        print(f"ERROR: [PREDICT] Failed to load LightGBM model bundle: {e}")
        raise

    try:
        # Extract features exactly in training order
        feature_cols = ["num_cores_req", "num_gpus_req", "mem_req"]
        x_raw = np.array([[
            float(job_features.get("num_cores_req", 0.0)),
            float(job_features.get("num_gpus_req", 0.0)),
            float(job_features.get("mem_req", 0.0))
        ]], dtype=np.float32)
        
        x_scaled = num_scaler.transform(x_raw)
        print(f"DEBUG: [PREDICT] Preprocessed input array: {x_scaled}")
    except Exception as e:
        print(f"ERROR: [PREDICT] Preprocessing failed: {e}")
        raise

    try:
        pred_scaled = float(model.predict(x_scaled)[0])
        print(f"DEBUG: [PREDICT] LightGBM forward pass successful. Scaled output: {pred_scaled:.6f}")
    except Exception as e:
        print(f"ERROR: [PREDICT] LightGBM forward pass failed: {e}")
        raise

    # Undo target scaling (back to Watts)
    try:
        pred_power = target_scaler.inverse_transform(np.array([[pred_scaled]]))[0, 0].item()
        
        # Ensure power is non-negative
        if pred_power < 0:
            print(f"WARNING: [PREDICT] Model predicted negative power ({pred_power:.2f}W), clipping to 0.")
            pred_power = 0.0

        print(f"DEBUG: [PREDICT] Final Power: {pred_power:.2f} Watts")
        return pred_power
    except Exception as e:
        print(f"ERROR: [PREDICT] Target de-scaling failed: {e}")
        raise


def load_workload_code(workload_name: str) -> str:
    if not workload_name:
        return ""
    
    # Try multiple possible search paths
    search_dirs = [
        BASE_DIR / "benchmarks_extractors",
        BASE_DIR.parent / "benchmarks_extractors",
        BASE_DIR.parent.parent / "benchmarks_extractors",
        BASE_DIR.parent.parent.parent / "benchmarks_extractors",
        BASE_DIR.parent.parent.parent.parent / "benchmarks_extractors",
        Path("/app/benchmarks_extractors"),
        Path("/home/nikosthedev/Desktop/ECEDiTS/benchmarks_extractors")
    ]
    
    for sd in search_dirs:
        candidate = sd / workload_name
        if candidate.exists() and candidate.is_file():
            try:
                return candidate.read_text(encoding="utf-8")
            except Exception as e:
                print(f"Error reading {candidate}: {e}")
    return ""


def query_ollama(model_name: str, messages: list, format_json: bool = False) -> str:
    try:
        from ollama import chat
        kwargs = {
            "model": model_name,
            "messages": messages,
        }
        if format_json:
            kwargs["format"] = "json"
        response = chat(**kwargs)
        return response.message.content
    except Exception as e:
        print(f"Ollama library query failed ({e}), falling back to direct REST request...")
        import requests
        try:
            url = f"{OLLAMA_API_URL}/api/chat"
            payload = {
                "model": model_name,
                "messages": messages,
                "stream": False
            }
            if format_json:
                payload["format"] = "json"
            resp = requests.post(url, json=payload, timeout=90)
            resp.raise_for_status()
            return resp.json()["message"]["content"]
        except Exception as rest_err:
            print(f"Direct REST request failed: {rest_err}")
            raise rest_err


def predict_p_value(workload_name: str, total_cores: int, num_gpus: int) -> float:
    if not workload_name:
        print("DEBUG: No workload name provided, using default p=0.5")
        return 0.5
        
    code = load_workload_code(workload_name)
    if not code:
        print(f"DEBUG: Could not load workload code for {workload_name}, using default p=0.5")
        return 0.5
        
    model_name = os.getenv("OLLAMA_MODEL_P_RAM", "nikosvolos2003/p-and-ram-tuned-qwen:latest")
    
    system_msg = """You are an expert system performance engineer.
Your task is to analyze a Python script's source code and predict its Amdahl's Law parallelizable fraction 'p' (between 0.0 and 1.0) on a target worker node.
Amdahl's Law: Time = Time_client * ((1 - p) + p * (Score_client / Score_worker)).
If the script is highly parallelizable (e.g. uses multiprocessing, threading, or parallel computation libraries over multiple cores), 'p' should be high (0.8 to 0.99).
If the script is strictly single-threaded (e.g. uses a single while/for loop on a single process without libraries that parallelize automatically), 'p' should be low (0.0 to 0.2).
If it has moderate parallelization or is bottlenecked by CPU/IO mix, 'p' should be moderate (0.3 to 0.7).
Analyze the code structure, check if it uses multiple processes/threads or parallel loops, and inspect the worker's resources.
Output your evaluation ONLY as a valid JSON object matching the schema below. Do not include markdown formatting or code fences outside of the JSON."""

    prompt = f"""WORKLOAD FILE: {workload_name}
WORKER RESOURCES:
- Total Cores: {total_cores}
- Number of GPUs: {num_gpus}

WORKLOAD CODE:
```python
{code}
```

INSTRUCTION: Analyze the code and predict the parallelizable fraction 'p'.
JSON SCHEMA:
{{
  "p_value": float (0.0 to 1.0),
  "reasoning": "string explaining your prediction based on parallel constructs in the code and worker cores/GPUs"
}}"""

    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": prompt}
    ]
    
    try:
        _ensure_local_ollama_runtime(model_name)
    except Exception as e:
        print(f"Ollama runtime initialization failed: {e}")
        return 0.5

    try:
        response_text = query_ollama(model_name, messages, format_json=True)
        payload = _strip_code_fences(response_text)
        parsed = json.loads(payload)
        p_key = next((k for k in ["p_value", "p"] if k in parsed), None)
        p = float(parsed[p_key]) if p_key is not None else 0.5
        reasoning = parsed.get("reasoning", "")
        p = max(0.0, min(1.0, p))
        if num_gpus > 0 or (workload_name and "gpu_" in workload_name.lower()):
            if workload_name and "memory" in workload_name.lower():
                p = max(0.85, p)
            else:
                p = max(0.98, p)
        print(f"🔮 [Amdahl LLM Agent] Workload: {workload_name} | Cores: {total_cores} | Predicted p: {p:.3f} | Reasoning: {reasoning}")
        return p
    except Exception as e:
        print(f"⚠️ [Amdahl LLM Agent] Prediction failed: {e}. Using default p = 0.5")
        return 0.5
def get_total_threads(cpu_model: str) -> int:
    if not cpu_model or not isinstance(cpu_model, str):
        return 8
    clean = cpu_model.lower()
    TOTAL_THREADS_MAP = {
        "i5-12450H": 12,
        "i7-12650H": 16,
        "7900X": 24,
        "7900": 24,
        "12450h": 12,
        "12650h": 16
    }
    for k, v in TOTAL_THREADS_MAP.items():
        if k.lower() in clean:
            return v
            
    match = re.search(r'\bc=(\d+)\b', clean)
    if match:
        return int(match.group(1))
        
    return 8

def is_laptop_gpu(gpu_model: str) -> bool:
    if not gpu_model or not isinstance(gpu_model, str):
        return False
    gpu_clean = gpu_model.lower()
    return any(x in gpu_clean for x in ["laptop", "mobile", "lptp", "max-q"])

def is_laptop_cpu(cpu_model: str) -> bool:
    if not cpu_model or not isinstance(cpu_model, str):
        return False
    cpu_clean = cpu_model.lower()
    return any(x in cpu_clean for x in ["laptop", "mobile", "12450h", "12650h"])



def find_price(model_name: str, client_model: str, client_time: str, location: str, total_cores: int = 1, total_memory_mb: int = 1024, num_gpus: int = 0, workload_name: str = None, p_value: float = None):
    # Verify file exists before starting
    pt_path = BASE_DIR / "mlp_power_predictor.pth"
    print(f"DEBUG: [FIND_PRICE] Checking for model at: {pt_path} (Exists: {pt_path.exists()})")
    if pt_path.exists():
        print(f"DEBUG: [FIND_PRICE] Model file size: {pt_path.stat().st_size} bytes")

    print(f"DEBUG: [FIND_PRICE] Resolving score for client model: {client_model}")
    score_client = find_reference_score(client_model)
    print(f"DEBUG: [FIND_PRICE] Client score: {score_client}")
    
    print(f"DEBUG: [FIND_PRICE] Resolving score for my model: {model_name}")
    my_score = find_reference_score(model_name)
    print(f"DEBUG: [FIND_PRICE] My score: {my_score}")
    
    if my_score == 0:
        print("WARNING: [FIND_PRICE] My score is 0, using 1.0 to avoid division by zero")
        my_score = 1.0

    # Use pre-calculated p_value if available, else predict it using local Ollama p-and-ram-tuned-ministral agent
    if p_value is not None:
        p = p_value
        print(f"DEBUG: [FIND_PRICE] Using provided p_value={p:.3f} (bypassing local prediction)")
    else:
        p = predict_p_value(workload_name, total_cores, num_gpus)
    
    # Helper definitions for advanced time prediction scaling
    MEM_CHANNELS = {
        "i7-12650H": 2.0,
        "7900X": 2.0,
        "i5-12450H": 2.0,
        "4314": 8.0,
        "2660 v3": 4.0
    }
    
    CPU_YEAR = {
        "2660 v3": 2014,
        "4314": 2021,
        "i7-12650H": 2022,
        "7900X": 2022,
        "i5-12450H": 2022
    }
    
    def get_mem_channels(model: str) -> float:
        for k, v in MEM_CHANNELS.items():
            if k in model: return v
        return 2.0
        
    def get_cpu_year(model: str) -> int:
        for k, v in CPU_YEAR.items():
            if k in model: return v
        return 2022
        
    def get_thermal_coefficient(name: str) -> float:
        name_lower = name.lower()
        if any(x in name_lower for x in ["laptop", "mobile", "max-q"]) or name_lower.endswith("h") or name_lower.endswith("u"):
            return 0.70
        return 1.0

    def get_known_cpu_score(model: str) -> float:
        clean = model.lower()
        if "12650h" in clean:
            return 21462.0
        if "7900x" in clean:
            return 51264.0
        if "12450h" in clean:
            return 15970.0
        if "4314" in clean or "silver" in clean:
            return 28623.0
        if "2660" in clean:
            return 13014.0
        return None

    def runs_on_cpu(gpu_model: str) -> bool:
        if not gpu_model or not isinstance(gpu_model, str):
            return True
        m = gpu_model.lower()
        return "k80" in m or "a40" in m

    def get_cpu_score_for_gpu(gpu_name: str) -> float:
        clean = gpu_name.lower()
        if "12650" in clean or "4070" in clean:
            return 21462.0
        if "7900" in clean or "5060" in clean:
            return 51264.0
        if "12450" in clean or "3050" in clean:
            return 15970.0
        if "4314" in clean or "silver" in clean or "a40" in clean:
            return 28623.0
        if "2660" in clean or "k80" in clean:
            return 13014.0
        return 15000.0

    is_gpu_workload = (MODE == "gpu")
    score_client_eff = score_client
    my_score_eff = my_score
    
    if is_gpu_workload:
        # Determine client CPU score for serial portion
        client_cpu_score = get_cpu_score_for_gpu(client_model)
        
        # Apply thermal throttling coefficient for GPUs
        score_client_eff = score_client * get_thermal_coefficient(client_model)
        my_score_eff *= get_thermal_coefficient(model_name)
        
        # Symmetrically scale reference if running on CPU fallback
        if runs_on_cpu(client_model):
            score_client_eff = client_cpu_score
            if "k80" in client_model.lower():
                score_client_eff *= 0.38
            else:
                score_client_eff *= 0.60
        
        # Determine local CPU name
        local_cpu = "Unknown CPU"
        try:
            with open("/proc/cpuinfo", "r") as f:
                for line in f:
                    if "model name" in line.lower():
                        local_cpu = line.split(":")[1].strip()
                        break
        except Exception:
            pass
            
        # Apply memory bandwidth scaling for GPU memory stress (since it relies on PCIE and CPU randn)
        if workload_name and "memory" in workload_name.lower():
            score_client_eff *= (get_mem_channels(client_model) ** 0.45)
            my_score_eff *= (get_mem_channels(local_cpu) ** 0.45)
            
        # Resolve target CPU score for serial portion
        local_cpu_score = get_known_cpu_score(local_cpu)
        if local_cpu_score is None:
            try:
                local_cpu_score = find_reference_score(local_cpu)
            except Exception:
                local_cpu_score = 15000.0
                
        S_serial = client_cpu_score / max(1.0, local_cpu_score)
        
        if not runs_on_cpu(model_name):
            tgt_parallel = my_score_eff
        else:
            tgt_parallel = local_cpu_score
            if "k80" in model_name.lower():
                tgt_parallel *= 0.38
            else:
                tgt_parallel *= 0.60
                
        S_parallel = score_client_eff / max(1.0, tgt_parallel)
        scaling_factor = (1.0 - p) * S_serial + p * S_parallel
    else:
        # CPU mode
        my_total_threads = get_total_threads(model_name)
        
        # Physical vs logical cores scaling
        phys_target = my_total_threads / 2
        if total_cores <= phys_target:
            eff_cores_target = total_cores
        else:
            eff_cores_target = phys_target + (total_cores - phys_target) * 0.05
            
        # Target eff score
        my_score_eff = my_score * get_thermal_coefficient(model_name) * (eff_cores_target / my_total_threads)
        
        # Client eff score (runs at 100% capacity)
        score_client_eff = score_client * get_thermal_coefficient(client_model)
        
        # Memory channels scaling for memory-bound workloads
        if workload_name and "memory" in workload_name.lower():
            my_score_eff *= (get_mem_channels(model_name) ** 1.1)
            score_client_eff *= (get_mem_channels(client_model) ** 1.1)
        # Release year scaling for recursion
        elif workload_name and "recursion" in workload_name.lower():
            my_score_eff *= (1.0 if get_cpu_year(model_name) >= 2021 else 0.2)
            score_client_eff *= (1.0 if get_cpu_year(client_model) >= 2021 else 0.2)
            
        score_ratio_raw = score_client_eff / max(1.0, my_score_eff)
        
        # RAM-dampening on the score ratio
        ram_mb_clamped = min(64000.0, float(total_memory_mb))
        d = 0.5 + 0.5 / (1.0 + (ram_mb_clamped / 256.0))
        score_ratio = (score_ratio_raw) ** d
        
        # Core contention factor
        k_contention = 0.007
        eta = 1.0 / (1.0 + k_contention * total_cores)
        
        S_serial = score_client / max(1.0, my_score)
        scaling_factor = ((1.0 - p) * S_serial + p * score_ratio) * eta

    if my_score_eff == 0:
        my_score_eff = 1.0

    execution_time = float(client_time) * scaling_factor
    print(f"DEBUG: [FIND_PRICE] Advanced Amdahl's Law applied: p={p:.3f}, scaling_factor={scaling_factor:.4f} -> execution time: {execution_time:.2f}s")
    
    # Estimate target hardware specs dynamically from PassMark / OpenCL score
    if MODE == "gpu":
        if model_name and "a40" in model_name.lower():
            my_tdp = 300.0
            my_idle = 20.0
        elif model_name and "k80" in model_name.lower():
            my_tdp = 150.0
            my_idle = 25.0
        elif my_score < 25000:
            my_tdp = 30.0
            my_idle = 4.0
        elif my_score < 50000:
            my_tdp = 50.0
            my_idle = 6.0
        elif my_score < 80000:
            my_tdp = 75.0
            my_idle = 8.0
        elif my_score < 130000:
            my_tdp = 120.0
            my_idle = 12.0
        elif my_score < 180000:
            my_tdp = 200.0
            my_idle = 15.0
        else:
            my_tdp = 300.0
            my_idle = 20.0
    else:
        model_name_lower = model_name.lower()
        if "xeon" in model_name_lower:
            if "4314" in model_name_lower or "silver" in model_name_lower:
                my_tdp = 135.0
                my_idle = 35.0
            elif "2660" in model_name_lower:
                my_tdp = 105.0
                my_idle = 30.0
            else:
                my_tdp = 120.0
                my_idle = 30.0
        elif "12650h" in model_name_lower or "12450h" in model_name_lower:
            my_tdp = 45.0
            my_idle = 8.0
        elif "7900x" in model_name_lower:
            my_tdp = 170.0
            my_idle = 17.0
        elif my_score < 8000:
            my_tdp = 15.0
            my_idle = 3.0
        elif my_score < 16000:
            my_tdp = 45.0
            my_idle = 8.0
        elif my_score < 30000:
            my_tdp = 65.0
            my_idle = 10.0
        elif my_score < 45000:
            my_tdp = 125.0
            my_idle = 15.0
        else:
            my_tdp = 170.0
            my_idle = 17.0

    my_total_threads = get_total_threads(model_name)
    try:
        import psutil
        my_ram_capacity = float(psutil.virtual_memory().total) / (1024.0 * 1024.0)
    except Exception:
        my_ram_capacity = 64000.0 if my_score > 30000 else 16000.0

    # Project raw job allocations to the baseline datacenter node features (IBM POWER9 + V100)
    core_fraction = (1.0 - p) + p * (float(total_cores) / float(my_total_threads))
    num_cores_req = core_fraction * 32.0
    num_cores_req = max(1.0, min(32.0, num_cores_req))
    
    num_gpus_req = 4.0 if MODE == "gpu" else 0.0
    
    mem_req = (float(total_memory_mb) / float(my_ram_capacity)) * 512.0
    mem_req = max(8.0, min(512.0, mem_req))
    
    job_features = {
        "num_cores_req": num_cores_req,
        "num_gpus_req": num_gpus_req,
        "num_nodes_req": 1.0,
        "mem_req": mem_req, # in GB
        "num_tasks": 0,
        "run_time": execution_time,
        "shared": 0,
        "priority": 99175,
        "partition": 1,
    }
    
    # Try to use actual ML model for power prediction
    debug_msg = ""
    try:
        watts_raw = predict_power(job_features)
        
        # Scale by TDP ratio and bound physically
        watts_scaled = watts_raw * (my_tdp / 300.0)
        
        # Apply workload activity factor for memory-bound GPU workloads
        if MODE == "gpu" and workload_name and "memory" in workload_name.lower():
            active_power = max(0.0, watts_scaled - my_idle)
            watts_scaled = active_power * 0.20 + my_idle
            
        watts_prediction = max(my_idle, min(my_tdp, watts_scaled))
        
        feat_str = f"num_cores_req={num_cores_req:.2f}, num_gpus_req={num_gpus_req:.1f}, mem_req={mem_req:.2f}GB"
        debug_msg = f"🔮 [MLP INFO] Projected Inputs: [{feat_str}] -> Raw MLP: {watts_raw:.2f}W, Scaled: {watts_prediction:.2f} Watts (Estimated TDP: {my_tdp:.0f}W, Idle: {my_idle:.0f}W, dampener p: {p:.3f})"
    except Exception as e:
        debug_msg = f"⚠️ [CONFIRMATION] ML Power prediction pipeline failed with ERROR: {e}; using hardcoded fallback (1000.0 Watts)."
        import traceback
        traceback.print_exc()
        watts_prediction = 1000.0 # last resort fallback

    total_price = execution_time * find_kWH(location) * (watts_prediction / 1000)
    total_price = round(total_price, 2)
    print(f"DEBUG: [FIND_PRICE] Price Calculation: {execution_time:.2f} * {find_kWH(location)} * {(watts_prediction / 1000):.4f} = {total_price}")
    print(debug_msg)
    
    return total_price, watts_prediction, execution_time, debug_msg
