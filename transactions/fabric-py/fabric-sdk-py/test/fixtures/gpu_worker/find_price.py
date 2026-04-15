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


def _resolve_gpu_bench_dir() -> Path:
    # Prefer study files copied directly in gpu_worker root.
    primary = BASE_DIR / "benchmarks_source" / "nanoreview"
    if primary.exists():
        return primary

    # Fallback to nested copy if present.
    fallback = BASE_DIR / "score_extraction_study" / "benchmarks_source" / "nanoreview"
    return fallback


GPU_BENCH_DIR = _resolve_gpu_bench_dir()
GPU_TERMINAL_SCRIPT = BASE_DIR / "implementation" / "gpu_terminal_nanoreview.py"
GPU_CSV_FILES = [
    GPU_BENCH_DIR / "desktop_gpu_nanoreview.csv",
    GPU_BENCH_DIR / "laptop_gpu_nanoreview.csv",
]
GPU_HTML_FILES = [
    GPU_BENCH_DIR / "desktop_gpu_nanoreview.html",
    GPU_BENCH_DIR / "laptop_gpu_nanoreview.html",
]
EXTRACTOR_SCRIPT = GPU_BENCH_DIR / "extract_gpu_list.py"
OLLAMA_API_URL = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_MODEL_NAME = os.getenv("OLLAMA_MODEL", "ministral-3:3b")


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


def _parse_llm_score(llm_output: str) -> float:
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
        raise ValueError("gpu_terminal_nanoreview.py returned empty output")

    # The program may print informational lines before JSON. Parse the latest JSON object.
    candidates = re.findall(r"\{[\s\S]*?\}", text)
    for raw_json in reversed(candidates):
        try:
            return _parse_llm_score(raw_json)
        except Exception:
            continue

    # Fallback: try line-by-line parse from bottom.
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

    # Fast path: server already ready.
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

        for _ in range(60):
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

    # Ensure model exists locally in this container image/runtime.
    list_output = subprocess.check_output(["ollama", "list"], env=env, text=True)
    if OLLAMA_MODEL_NAME not in list_output:
        subprocess.run(["ollama", "pull", OLLAMA_MODEL_NAME], env=env, check=True)


def _resolve_with_terminal_program(model_name: str) -> float:
    if not GPU_TERMINAL_SCRIPT.exists():
        raise RuntimeError("gpu_terminal_nanoreview.py not found")

    _ensure_local_ollama_runtime()
    _ensure_gpu_score_tables()

    env = os.environ.copy()
    env["OLLAMA_HOST"] = OLLAMA_API_URL

    proc = subprocess.run(
        ["python3", str(GPU_TERMINAL_SCRIPT), "both"],
        input=f"{model_name}\n",
        text=True,
        capture_output=True,
        env=env,
        cwd=str(BASE_DIR),
        check=False,
        timeout=300,
    )

    if proc.returncode != 0:
        raise RuntimeError(
            "gpu_terminal_nanoreview.py failed "
            f"(exit={proc.returncode}): {(proc.stderr or proc.stdout or '').strip()[-600:]}"
        )

    return _parse_score_from_program_output(proc.stdout)


def _generate_gpu_csv_from_local_html() -> None:
    if not EXTRACTOR_SCRIPT.exists():
        return

    spec = importlib.util.spec_from_file_location("extract_gpu_list", EXTRACTOR_SCRIPT)
    if spec is None or spec.loader is None:
        return

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    # If local HTML pages are missing, try downloading fresh copies first.
    if (not all(path.exists() for path in GPU_HTML_FILES)) and hasattr(module, "download_all_html_files"):
        try:
            module.download_all_html_files(GPU_BENCH_DIR)
        except Exception:
            # If network download fails, conversion can still try existing local files.
            pass

    for html_file in GPU_HTML_FILES:
        if html_file.exists() and hasattr(module, "convert_file"):
            module.convert_file(html_file)


def _ensure_gpu_score_tables() -> None:
    if all(path.exists() for path in GPU_CSV_FILES):
        return

    _generate_gpu_csv_from_local_html()

    if not any(path.exists() for path in GPU_CSV_FILES):
        raise FileNotFoundError(
            "GPU benchmark CSV files are missing in gpu_worker/benchmarks_source/nanoreview"
        )


def find_reference_score(model_name: str) -> float:
    """Resolve a GPU score by running gpu_terminal_nanoreview.py as-is."""
    return _resolve_with_terminal_program(model_name)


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
        "Cape Town,": 0.14,
        "Paris": 0.32,
    }
    return electricity_prices.get(location, 0.20)


def get_system_features(run_time=3600):
    """Return a dict of model-ready features from the local system."""
    
    features = {
        "cores_per_task": 1,
        "num_cores_req": 1,
        "num_gpus_req": 1,
        "num_nodes_req": 1,
        "mem_req": 1,
        "num_tasks": 1,
        "run_time": run_time,    # user-provided or default
        "shared": 0,
        "priority": 99175,       # pick from bundle["ohe_columns"]
        "partition": 1           # pick from bundle["ohe_columns"]
    }

    return features

def preprocess_input(job_features: dict, bundle: dict) -> torch.Tensor:
    """
    Converts a raw feature dict into a scaled + encoded tensor for the model.
    """

    numeric_cols = ["cores_per_task", "num_cores_req", "num_gpus_req",
                    "num_nodes_req", "mem_req", "num_tasks", "run_time"]
    categorical_cols = ["shared", "priority", "partition"]
    ohe_cols = bundle["ohe_columns"]

    # 1️⃣ Scale numeric features
    numeric_vals = []
    for col, mean, scale in zip(numeric_cols, bundle["numeric_means"], bundle["numeric_scales"]):
        val = float(job_features.get(col, 0))
        numeric_vals.append((val - mean) / scale)
    numeric_array = np.array(numeric_vals, dtype=np.float32)

    # 2️⃣ One-hot encode categorical features
    ohe_vector = np.zeros(len(ohe_cols), dtype=np.float32)
    for i, ohe_col in enumerate(ohe_cols):
        cat, val = ohe_col.split("_", 1)
        if str(job_features.get(cat)) == val:
            ohe_vector[i] = 1.0

    # 3️⃣ Combine numeric + categorical
    x = np.concatenate([numeric_array, ohe_vector])
    return torch.tensor(x, dtype=torch.float32).unsqueeze(0)

def predict_power(job_features: dict) -> float:
    model, bundle = get_model_bundle()
    x = preprocess_input(job_features, bundle)
    with torch.no_grad():
        pred_scaled = model(x).item()

    # Undo target scaling (back to Watts)
    pred_power = pred_scaled * bundle["target_scale"] + bundle["target_mean"]
    return pred_power / 1000



def find_price(gpu_model: str, client_reference_model: str, client_time: str, location: str):
    score_client = find_reference_score(client_reference_model)
    my_score = find_reference_score(gpu_model)
    if my_score == 0:
        my_score = 1.0
    execution_time = float(client_time) * score_client / my_score 
    job_features = get_system_features()
    kW_prediction = predict_power(job_features)
    total_price = execution_time * find_kWH(location) * kW_prediction
    return total_price, kW_prediction, execution_time

# if __name__ == "__main__":
#     print(find_price("12th Gen Intel Core i7-12650H", "12th Gen Intel Core i7-12650H", 1000, "London", 2))


# if __name__ == "__main__":
#     find_cpu_score("12th Gen Intel Core i7-12650H")
#     find_cpu_score("12th Gen Intel Core i7-12650H")
#     find_cpu_score("12th Gen Intel Core i7-12650H")

#     find_cpu_score("AMD Turion II N550 Dual-Core")
#     find_cpu_score("AMD Turion II N550 Dual-Core")
#     find_cpu_score("AMD Turion II N550 Dual-Core")

#     find_cpu_score("Apple M2 Max 12 Core 3680 MHz")
#     find_cpu_score("Apple M2 Max 12 Core 3680 MHz")
#     find_cpu_score("Apple M2 Max 12 Core 3680 MHz")