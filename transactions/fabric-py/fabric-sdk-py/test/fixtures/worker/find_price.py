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
CPU_TERMINAL_SCRIPT = BASE_DIR / "implementation" / "cpu_terminal_passmark.py"
PASSMARK_DIR = BASE_DIR / "benchmarks_source" / "passmark"
CPU_CSV_FILE = PASSMARK_DIR / "cpu_benchmark_list.csv"
CPU_HTML_FILE = PASSMARK_DIR / "cpu_list.html"
CPU_EXTRACT_SCRIPT = PASSMARK_DIR / "extract_cpu_list.py"

OLLAMA_API_URL = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_MODEL_NAME = os.getenv("OLLAMA_MODEL", "ministral-3:3b")
OLLAMA_READY_TIMEOUT_SECONDS = int(os.getenv("OLLAMA_READY_TIMEOUT_SECONDS", "120"))
CPU_MODEL_TIMEOUT_SECONDS = int(os.getenv("CPU_MODEL_TIMEOUT_SECONDS", "900"))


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
        raise ValueError("cpu_terminal_passmark.py returned empty output")

    # The terminal program can print info lines before JSON; parse the last JSON object.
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


def _ensure_cpu_score_table() -> None:
    if CPU_CSV_FILE.exists():
        return

    if not CPU_EXTRACT_SCRIPT.exists():
        raise FileNotFoundError(f"Missing extractor script: {CPU_EXTRACT_SCRIPT}")

    spec = importlib.util.spec_from_file_location("extract_cpu_list", CPU_EXTRACT_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("Could not load CPU extractor module")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    if not CPU_HTML_FILE.exists() and hasattr(module, "download_cpu_list"):
        module.download_cpu_list(CPU_HTML_FILE)

    if hasattr(module, "extract_cpu_data"):
        module.extract_cpu_data(CPU_HTML_FILE, CPU_CSV_FILE)

    if not CPU_CSV_FILE.exists():
        raise FileNotFoundError(f"CPU benchmark CSV was not generated: {CPU_CSV_FILE}")


def _resolve_with_terminal_program(model_name: str) -> float:
    if not CPU_TERMINAL_SCRIPT.exists():
        raise RuntimeError("cpu_terminal_passmark.py not found")

    _ensure_local_ollama_runtime()
    _ensure_cpu_score_table()

    env = os.environ.copy()
    env["OLLAMA_HOST"] = OLLAMA_API_URL

    start = time.time()
    proc = subprocess.run(
        ["python3", str(CPU_TERMINAL_SCRIPT)],
        input=f"{model_name}\\n",
        text=True,
        capture_output=True,
        env=env,
        cwd=str(CPU_TERMINAL_SCRIPT.parent),
        check=False,
        timeout=CPU_MODEL_TIMEOUT_SECONDS,
    )
    elapsed = time.time() - start

    if proc.returncode != 0:
        raise RuntimeError(
            "cpu_terminal_passmark.py failed "
            f"(exit={proc.returncode}): {(proc.stderr or proc.stdout or '').strip()[-600:]}"
        )

    score = _parse_score_from_program_output(proc.stdout)
    print(
        f"[CPU score] model='{model_name}' resolved score={score} "
        f"in {elapsed:.2f}s (timeout={CPU_MODEL_TIMEOUT_SECONDS}s)",
        flush=True,
    )
    return score


def find_cpu_score(cpu_model: str) -> float:
    return _resolve_with_terminal_program(cpu_model)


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
        "num_gpus_req": 0,
        "num_nodes_req": 1,
        "mem_req": 1,
        "num_tasks": 1,
        "run_time": run_time,
        "shared": 0,
        "priority": 99175,
        "partition": 1,
    }

    return features


def preprocess_input(job_features: dict, bundle: dict) -> torch.Tensor:
    """
    Converts a raw feature dict into a scaled + encoded tensor for the model.
    """

    numeric_cols = [
        "cores_per_task",
        "num_cores_req",
        "num_gpus_req",
        "num_nodes_req",
        "mem_req",
        "num_tasks",
        "run_time",
    ]
    ohe_cols = bundle["ohe_columns"]

    numeric_vals = []
    for col, mean, scale in zip(numeric_cols, bundle["numeric_means"], bundle["numeric_scales"]):
        val = float(job_features.get(col, 0))
        numeric_vals.append((val - mean) / scale)
    numeric_array = np.array(numeric_vals, dtype=np.float32)

    ohe_vector = np.zeros(len(ohe_cols), dtype=np.float32)
    for i, ohe_col in enumerate(ohe_cols):
        cat, val = ohe_col.split("_", 1)
        if str(job_features.get(cat)) == val:
            ohe_vector[i] = 1.0

    x = np.concatenate([numeric_array, ohe_vector])
    return torch.tensor(x, dtype=torch.float32).unsqueeze(0)


def predict_power(job_features: dict) -> float:
    model, bundle = get_model_bundle()
    x = preprocess_input(job_features, bundle)
    with torch.no_grad():
        pred_scaled = model(x).item()

    pred_power = pred_scaled * bundle["target_scale"] + bundle["target_mean"]
    return pred_power / 1000


def find_price(cpu_model: str, client_cpu: str, client_time: str, location: str):
    score_client = find_cpu_score(client_cpu)
    my_score = find_cpu_score(cpu_model)
    if my_score == 0:
        my_score = 1.0

    execution_time = float(client_time) * score_client / my_score
    job_features = get_system_features()
    kW_prediction = predict_power(job_features)
    total_price = execution_time * find_kWH(location) * kW_prediction
    return total_price, kW_prediction, execution_time
