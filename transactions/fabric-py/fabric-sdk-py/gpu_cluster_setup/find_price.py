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
OLLAMA_MODEL_NAME = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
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
def _ensure_local_ollama_runtime() -> None:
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
    if OLLAMA_MODEL_NAME not in list_output:
        subprocess.run(["ollama", "pull", OLLAMA_MODEL_NAME], env=env, check=True)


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
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"DEBUG: [PREDICT] Using device: {device}")
    
    try:
        model, bundle = get_model_bundle()
        print("DEBUG: [PREDICT] Model and bundle loaded successfully.")
    except Exception as e:
        print(f"ERROR: [PREDICT] Failed to load model bundle: {e}")
        raise

    model.to(device)
    
    try:
        x = preprocess_input(job_features, bundle).to(device)
        print(f"DEBUG: [PREDICT] Input tensor shape: {x.shape}")
        print(f"DEBUG: [PREDICT] Input tensor values: {x}")
    except Exception as e:
        print(f"ERROR: [PREDICT] Preprocessing failed: {e}")
        raise

    try:
        with torch.no_grad():
            pred_scaled = model(x).item()
        print(f"DEBUG: [PREDICT] Model forward pass successful. Scaled output: {pred_scaled:.6f}")
    except Exception as e:
        print(f"ERROR: [PREDICT] Model forward pass failed: {e}")
        raise

    # Undo target scaling (back to Watts)
    try:
        t_mean = bundle["target_mean"]
        t_scale = bundle["target_scale"]
        pred_power = pred_scaled * t_scale + t_mean
        
        # Ensure power is non-negative
        if pred_power < 0:
            print(f"WARNING: [PREDICT] Model predicted negative power ({pred_power:.2f}W), clipping to 0.")
            pred_power = 0.0

        print(f"DEBUG: [PREDICT] Final Power: ({pred_scaled:.4f} * {t_scale:.2f}) + {t_mean:.2f} = {pred_power:.2f} Watts")
        return pred_power
    except Exception as e:
        print(f"ERROR: [PREDICT] Target de-scaling failed: {e}")
        raise


def find_price(model_name: str, client_model: str, client_time: str, location: str, total_cores: int = 1, total_memory_mb: int = 1024, num_gpus: int = 0):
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

    execution_time = float(client_time) * score_client / my_score
    print(f"DEBUG: [FIND_PRICE] Calculated execution time: {execution_time:.2f}s")
    
    job_features = get_system_features(total_cores, total_memory_mb, num_gpus, run_time=execution_time)
    
    # Try to use actual ML model for power prediction
    debug_msg = ""
    try:
        watts_prediction = predict_power(job_features)
        # Format features for debug message
        feat_str = ", ".join([f"{k}={v}" for k, v in job_features.items()])
        debug_msg = f"🔮 [MLP INFO] Inputs: [{feat_str}] -> Predicted Outcome: {watts_prediction:.2f} Watts"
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
