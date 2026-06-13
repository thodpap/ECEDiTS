import os
import re
import json
import subprocess
import time
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import torch
import torch.nn as nn
from pathlib import Path
from sklearn.preprocessing import StandardScaler

# Resolve directories
BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
ALL_BENCHMARKS_CSV = PROJECT_ROOT / "benchmarks_extractors" / "results" / "all_benchmarks.csv"
BENCHMARKS_DIR = PROJECT_ROOT / "benchmarks_extractors"
OLLAMA_API_URL = "http://127.0.0.1:11434"

# Map benchmark name in CSV to file path
BENCHMARK_FILE_MAP = {
    "gpu_fft_stress": "gpu/gpu_fft_stress.py",
    "gpu_matrix_mul": "gpu/gpu_matrix_mul.py",
    "gpu_memory_stress": "gpu/gpu_memory_stress.py",
    "cpu_matrix_mul": "cpu/matrix_mul.py",
    "cpu_recursion": "cpu/recursion_stress.py",
    "cpu_prime_search": "cpu/prime_search.py",
    "cpu_compression": "cpu/compression_stress.py",
    "cpu_memory_stress": "cpu/memory_stress.py"
}

TOTAL_CORES_MAP = {
    "i5-12450H": 8,
    "i7-12650H": 10,
    "7900X": 12
}

TOTAL_THREADS_MAP = {
    "i5-12450H": 12,
    "i7-12650H": 16,
    "7900X": 24
}

# CPU Specifications (TDP, Idle, Total Threads, RAM capacity in MB)
CPU_SPECS = {
    "7900X": {"tdp": 170.0, "idle": 17.0, "threads": 24, "ram": 64000.0},
    "12450H": {"tdp": 45.0, "idle": 8.0, "threads": 12, "ram": 16000.0},
    "12650H": {"tdp": 45.0, "idle": 8.0, "threads": 16, "ram": 16000.0},
    "default": {"tdp": 65.0, "idle": 10.0, "threads": 8, "ram": 16000.0}
}

# GPU Specifications (TDP, Idle)
GPU_SPECS = {
    "5060": {"tdp": 190.0, "idle": 20.0},
    "3050": {"tdp": 68.0, "idle": 5.0},
    "4070": {"tdp": 200.0, "idle": 15.0},
    "default": {"tdp": 100.0, "idle": 10.0}
}

# Baseline Datacenter Node Specifications (IBM POWER9 AC922 + NVIDIA V100)
BASE_CPU_SCORE = 32000.0  # PassMark score for 2x16 cores POWER9 AC922
BASE_GPU_SCORE = 85000.0  # Geekbench OpenCL score for Volta V100 GPU

class TunableMLP(nn.Module):
    def __init__(self, in_feats: int, num_layers: int, num_neurons: int, dropout: float):
        super().__init__()
        layers = []
        curr_in = in_feats
        for i in range(num_layers):
            layers.append(nn.Linear(curr_in, num_neurons))
            layers.append(nn.ReLU())
            if dropout > 0:
                layers.append(nn.Dropout(dropout))
            curr_in = num_neurons
        layers.append(nn.Linear(curr_in, 1))
        self.net = nn.Sequential(*layers)
        
    def forward(self, x):
        return self.net(x)

def calculate_mape(actuals, predicteds):
    actuals = np.array(actuals)
    predicteds = np.array(predicteds)
    actuals = np.where(actuals == 0, 1e-5, actuals)
    return np.mean(np.abs((actuals - predicteds) / actuals)) * 100

def _reduce_power(x):
    if isinstance(x, str) and x.startswith("["):
        try:
            vals = np.fromstring(re.sub(r"[\[\],]", " ", x), sep=" ")
        except ValueError:
            vals = np.array([])
        return np.nan if vals.size == 0 else float(vals.mean())
    return np.nan if pd.isna(x) else float(x)

def load_and_fit_scalers():
    csv_path = PROJECT_ROOT / "prediction" / "datasets" / "job_table.csv"
    print(f"▶ Loading {csv_path} to fit standard feature/target scalers...")
    df = pd.read_csv(csv_path)
    
    # Clean target
    df["node_power_consumption"] = df["node_power_consumption"].apply(_reduce_power)
    df.dropna(subset=["num_cores_req", "num_gpus_req", "mem_req", "node_power_consumption", "start_time"], inplace=True)
    
    # Chronological sort
    df["start_time"] = pd.to_datetime(df["start_time"])
    df.sort_values("start_time", inplace=True)
    df.reset_index(drop=True, inplace=True)
    
    # Split
    n_total = len(df)
    cut_idx = int(0.8 * n_total)
    train_val_df = df.iloc[:cut_idx].copy()
    train_size = int(len(train_val_df) * 0.9)
    train_df = train_val_df.iloc[:train_size].copy()
    
    # Scale features
    feature_cols = ["num_cores_req", "num_gpus_req", "mem_req"]
    X_train_raw = train_df[feature_cols].values
    y_train_raw = train_df["node_power_consumption"].values
    
    num_scaler = StandardScaler(with_mean=False)
    num_scaler.fit(X_train_raw)
    
    target_scaler = StandardScaler()
    target_scaler.fit(y_train_raw.reshape(-1, 1))
    
    return num_scaler, target_scaler

def get_cpu_specs(cpu_model: str) -> dict:
    cpu_clean = cpu_model.lower() if isinstance(cpu_model, str) else ""
    if "7900x" in cpu_clean:
        return CPU_SPECS["7900X"]
    elif "12450h" in cpu_clean:
        return CPU_SPECS["12450H"]
    elif "12650h" in cpu_clean:
        return CPU_SPECS["12650H"]
    return CPU_SPECS["default"]

def get_gpu_specs(gpu_model: str) -> dict:
    gpu_clean = gpu_model.lower() if isinstance(gpu_model, str) else ""
    if "5060" in gpu_clean:
        return GPU_SPECS["5060"]
    elif "3050" in gpu_clean:
        return GPU_SPECS["3050"]
    elif "4070" in gpu_clean:
        return GPU_SPECS["4070"]
    return GPU_SPECS["default"]

def get_total_threads(cpu_model: str) -> int:
    for k, v in TOTAL_THREADS_MAP.items():
        if k.lower() in cpu_model.lower():
            return v
    return 8

def is_laptop_gpu(gpu_model: str) -> bool:
    if not gpu_model or not isinstance(gpu_model, str):
        return False
    gpu_clean = gpu_model.lower()
    return any(x in gpu_clean for x in ["laptop", "mobile", "lptp", "max-q"])

def query_ollama(model_name: str, messages: list) -> str:
    import requests
    try:
        url = f"{OLLAMA_API_URL}/api/chat"
        payload = {
            "model": model_name,
            "messages": messages,
            "stream": False,
            "format": "json" if "p-and-ram" in model_name else None
        }
        resp = requests.post(url, json=payload, timeout=90)
        resp.raise_for_status()
        return resp.json()["message"]["content"]
    except Exception as e:
        print(f"Ollama query failed: {e}")
        try:
            from ollama import chat
            response = chat(model=model_name, messages=messages, format="json" if "p-and-ram" in model_name else None)
            return response.message.content
        except Exception as lib_err:
            print(f"Ollama library fallback failed: {lib_err}")
            raise lib_err

def _ensure_local_ollama_runtime(model_name: str) -> None:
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
    
    list_output = subprocess.check_output(["ollama", "list"], env=env, text=True)
    if model_name not in list_output:
        print(f"Pulling local Ollama model {model_name}...")
        subprocess.run(["ollama", "pull", model_name], env=env, check=True)

def normalize_hardware_name(user_input: str, is_gpu: bool) -> str:
    model_name = os.getenv("OLLAMA_MODEL", "nikosvolos2003/hardware-extractor-tuned-ministral:latest")
    if is_gpu:
        system_content = """You are a strict GPU model name extractor. 
Your ONLY job is to extract the core model identifier from the user input.
Output ONLY the core model ID.
Examples:
- Input: 'NVIDIA GeForce RTX 3050 Laptop GPU' -> Output: '3050 Laptop'
- Input: 'RTX 5060 Ti' -> Output: '5060 Ti'
"""
    else:
        system_content = """You are a strict CPU model name extractor. 
Your ONLY job is to extract the core model identifier from the user input.
Output ONLY the core model ID.
Examples:
- Input: '12th Gen Intel(R) Core(TM) i5-12450H' -> Output: '12450h'
- Input: 'AMD Ryzen 9 7900X 12-Core Processor' -> Output: '7900x'
"""
    prompt = f"Input: '{user_input}'\nOutput:"
    try:
        _ensure_local_ollama_runtime(model_name)
        response_text = query_ollama(model_name, [
            {'role': 'system', 'content': system_content},
            {'role': 'user', 'content': prompt}
        ])
        result = response_text.strip()
        result = re.sub(r'^```(?:json|text)?\s*|\s*```$', '', result, flags=re.IGNORECASE)
        result = result.split('\n')[0].replace('Output:', '').strip()
        return result if result else user_input
    except Exception as e:
        print(f"Agent name normalization failed: {e}")
        return user_input

def get_short_label(cpu_model: str, gpu_model: str, cores: int, is_gpu: bool) -> str:
    if is_gpu:
        gpu_clean = gpu_model.lower() if isinstance(gpu_model, str) else ""
        if "3050" in gpu_clean:
            gpu_lbl = "RTX 3050"
        elif "5060" in gpu_clean:
            gpu_lbl = "RTX 5060 Ti"
        elif "4070" in gpu_clean:
            gpu_lbl = "RTX 4070"
        else:
            gpu_lbl = gpu_model.split()[-1] if isinstance(gpu_model, str) else "GPU"
        return f"{gpu_lbl} (C={cores})"
    else:
        cpu_clean = cpu_model.lower() if isinstance(cpu_model, str) else ""
        if "12450h" in cpu_clean:
            cpu_lbl = "i5-12450H"
        elif "7900x" in cpu_clean:
            cpu_lbl = "Ryzen 9 7900X"
        elif "12650h" in cpu_clean:
            cpu_lbl = "i7-12650H"
        else:
            cpu_lbl = cpu_model.split()[-1] if isinstance(cpu_model, str) else "CPU"
        return f"{cpu_lbl} (C={cores})"

def get_cpu_passmark_score(cpu_model: str) -> float:
    fallbacks = {
        "i5-12450H": 14000.0,
        "i7-12650H": 22000.0,
        "7900X": 52000.0
    }
    
    normalized_name = normalize_hardware_name(cpu_model, is_gpu=False)
    print(f"🤖 [Score Agent] CPU Normalization: '{cpu_model}' -> '{normalized_name}'")
    
    def clean_cpu_string(s):
        s = s.lower()
        s = s.replace("(r)", "").replace("(tm)", "")
        s = s.replace("12th gen", "").replace("13th gen", "").replace("14th gen", "")
        s = s.replace("core", "").replace("processor", "").replace("cpu", "")
        s = s.replace("12-core", "").replace("16-core", "").replace("8-core", "")
        return " ".join(s.split())


    target_cleaned = clean_cpu_string(normalized_name)
    
    csv_path = PROJECT_ROOT / "score_extraction_benchmarks" / "benchmarks_source" / "passmark" / "cpu_benchmark_list.csv"
    if csv_path.exists():
        try:
            import csv
            with open(csv_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    db_name = row["CPU Name"].lower()
                    db_cleaned = clean_cpu_string(db_name)
                    if (target_cleaned in db_cleaned or db_cleaned in target_cleaned or
                        "12450h" in target_cleaned and "12450h" in db_cleaned or
                        "7900x" in target_cleaned and "7900x" in db_cleaned):
                        score = float(row["CPU Mark"].replace(",", ""))
                        print(f"Resolved CPU Mark: '{cpu_model}' -> '{row['CPU Name']}' = {score}")
                        return score
        except Exception as e:
            print(f"Error reading CPU list: {e}")
            
    for k, v in fallbacks.items():
        if k.lower() in target_cleaned:
            return v
    return 15000.0

def get_gpu_score(gpu_model: str) -> float:
    fallbacks = {
        "3050": 58733.0,
        "5060": 141028.0,
        "4070": 165000.0,
    }
    
    normalized_name = normalize_hardware_name(gpu_model, is_gpu=True)
    print(f"🤖 [Score Agent] GPU Normalization: '{gpu_model}' -> '{normalized_name}'")
    
    is_laptop = is_laptop_gpu(gpu_model)
    nanoreview_dir = PROJECT_ROOT / "score_extraction_benchmarks" / "benchmarks_source" / "nanoreview"
    
    if is_laptop:
        csv_paths = [
            nanoreview_dir / "laptop_gpu_nanoreview.csv",
            nanoreview_dir / "desktop_gpu_nanoreview.csv"
        ]
    else:
        csv_paths = [
            nanoreview_dir / "desktop_gpu_nanoreview.csv",
            nanoreview_dir / "laptop_gpu_nanoreview.csv"
        ]
        
    def clean_gpu_string(s):
        s = s.lower()
        s = s.replace("nvidia", "").replace("geforce", "").replace("amd", "").replace("radeon", "")
        s = s.replace("graphics", "").replace("gpu", "").replace("mobile", "").replace("laptop", "")
        s = re.sub(r'\(.*?\)', '', s)
        return " ".join(s.split())

    target_cleaned = clean_gpu_string(normalized_name)
    
    for path in csv_paths:
        if path.exists():
            try:
                import csv
                with open(path, 'r', encoding='utf-8') as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        db_name = row["gpu_name"]
                        db_cleaned = clean_gpu_string(db_name)
                        db_is_laptop = is_laptop_gpu(db_name)
                        if is_laptop == db_is_laptop:
                            if target_cleaned == db_cleaned or target_cleaned in db_cleaned or db_cleaned in target_cleaned:
                                score = float(row["geekbench_opencl"])
                                print(f"Resolved GPU Geekbench OpenCL Score: '{gpu_model}' -> '{db_name}' = {score}")
                                return score
            except Exception as e:
                print(f"Error reading {path}: {e}")
                
    for k, v in fallbacks.items():
        if k in target_cleaned:
            return v
    return 100000.0

def load_workload_code(workload_rel_path: str) -> str:
    path = BENCHMARKS_DIR / workload_rel_path
    if path.exists():
        try:
            return path.read_text(encoding="utf-8")
        except Exception as e:
            print(f"Error reading {path}: {e}")
    return ""

def predict_p_and_ram(workload_name: str, code: str) -> tuple:
    if not code:
        return 0.5, 1024.0
        
    model_name = os.getenv("OLLAMA_MODEL_P_RAM", "nikosvolos2003/p-and-ram-tuned-ministral:latest")
    system_msg = """You are an expert system performance and memory engineer.
Your task is to analyze a Python script's source code and predict:
1. Its Amdahl's Law parallelizable fraction 'p' (between 0.0 and 1.0).
2. Its peak memory usage in Megabytes (MB).
Output your evaluation ONLY as a valid JSON object matching the schema below. Do not include markdown formatting or code fences outside of the JSON."""

    prompt = f"""WORKLOAD FILE: {workload_name}
WORKLOAD CODE:
```python
{code}
```

INSTRUCTION: Analyze the code and predict 'p' and peak memory in MB.
JSON SCHEMA:
{{
  "p_value": float (0.0 to 1.0),
  "ram_value_mb": float (peak memory in MB),
  "reasoning": "string explaining your prediction"
}}"""

    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": prompt}
    ]
    
    try:
        _ensure_local_ollama_runtime(model_name)
        response_text = query_ollama(model_name, messages)
        clean_json = re.sub(r'^```json\s*|\s*```$', '', response_text.strip(), flags=re.IGNORECASE)
        match = re.search(r'\{.*\}', clean_json, re.DOTALL)
        if match:
            parsed = json.loads(match.group())
            p_key = next((k for k in ["p_value", "p"] if k in parsed), None)
            ram_key = next((k for k in ["ram_value_mb", "ram", "ram_usage_mb", "ram_usage"] if k in parsed), None)
            
            p = float(parsed[p_key]) if p_key is not None else 0.5
            ram = float(parsed[ram_key]) if ram_key is not None else 1024.0
            
            p = max(0.0, min(1.0, p))
            ram = max(16.0, ram)
            reasoning = parsed.get("reasoning", "")
            print(f"🔮 [P & RAM Agent] Predicted p={p:.3f}, VRAM/RAM={ram:.1f} MB for {workload_name}. Reason: {reasoning}")
            return p, ram
    except Exception as e:
        print(f"⚠️ [P & RAM Agent] Prediction failed for {workload_name}: {e}. Fallback to p=0.5, RAM=1024MB")
    return 0.5, 1024.0

def main():
    print("⏳ Loading benchmark results...")
    if not ALL_BENCHMARKS_CSV.exists():
        print(f"Error: {ALL_BENCHMARKS_CSV} not found! Please run the benchmarks suite first.")
        return
        
    df = pd.read_csv(ALL_BENCHMARKS_CSV)
    unique_benchmarks = df['benchmark_name'].unique()
    print(f"Found {len(unique_benchmarks)} unique benchmarks in results: {unique_benchmarks}")
    
    # 1. Fit data scalers using job_table.csv
    num_scaler, target_scaler = load_and_fit_scalers()
    
    # 2. Load System MLP hyperparameters and model weights
    meta_path = PROJECT_ROOT / "thesis_construction" / "watt_prediction_results" / "models" / "system_mlp_hyperparameters.json"
    print(f"▶ Loading System MLP parameters from {meta_path}...")
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    best_params = meta["best_hyperparameters"]
    
    model = TunableMLP(
        in_feats=3,
        num_layers=best_params["num_layers"],
        num_neurons=best_params["num_neurons"],
        dropout=best_params["dropout"]
    )
    
    model_path = PROJECT_ROOT / "thesis_construction" / "watt_prediction_results" / "models" / "system_mlp_model.pt"
    print(f"▶ Loading model weights from {model_path}...")
    model.load_state_dict(torch.load(model_path, map_location="cpu"))
    model.eval()
    
    simulation_results = []
    sns.set_theme(style="darkgrid")
    
    for bench in unique_benchmarks:
        # Load workload code
        rel_path = BENCHMARK_FILE_MAP.get(bench, "")
        code = load_workload_code(rel_path) if rel_path else ""
        
        # Predict p and ram using the p-and-ram-tuned-ministral agent
        p_llm, ram_llm = predict_p_and_ram(bench, code)
        
        # Filter all runs for this benchmark
        bench_df = df[df['benchmark_name'] == bench].reset_index(drop=True)
        num_runs = len(bench_df)
        
        if num_runs < 2:
            print(f"⚠️ Skip {bench}: Need at least 2 runs to evaluate combinations.")
            continue
            
        print(f"🧬 Evaluating {num_runs * (num_runs - 1)} combinations (Ref -> Tgt) for {bench}...")
        pairwise_runs = []
        is_gpu = bench.startswith("gpu_")
        
        for i in range(num_runs):
            ref_row = bench_df.iloc[i]
            ref_cpu = ref_row['cpu_model']
            ref_gpu = ref_row.get('gpu_model', None)
            ref_cores = int(ref_row['cores'])
            ref_watts = float(ref_row['average_watts'])
            
            # Ask score agent about reference hardware score
            if is_gpu:
                ref_score = get_gpu_score(ref_gpu)
            else:
                ref_score = get_cpu_passmark_score(ref_cpu)
                
            for j in range(num_runs):
                if i == j:
                    continue
                    
                tgt_row = bench_df.iloc[j]
                tgt_cpu = tgt_row['cpu_model']
                tgt_gpu = tgt_row.get('gpu_model', None)
                tgt_cores = int(tgt_row['cores'])
                tgt_watts = float(tgt_row['average_watts'])
                
                # Resolve specs of target node (TDP, Idle, threads, ram capacity)
                tgt_specs = get_cpu_specs(tgt_cpu)
                tgt_tdp = tgt_specs["tdp"]
                tgt_idle = tgt_specs["idle"]
                tgt_total_threads = tgt_specs["threads"]
                tgt_ram_capacity = tgt_specs["ram"]
                
                if is_gpu and tgt_gpu:
                    tgt_gpu_specs = get_gpu_specs(tgt_gpu)
                    tgt_tdp = tgt_gpu_specs["tdp"]
                    tgt_idle = tgt_gpu_specs["idle"]
                
                # Ask score agent about target hardware score
                if is_gpu:
                    tgt_score = get_gpu_score(tgt_gpu)
                else:
                    tgt_score = get_cpu_passmark_score(tgt_cpu)
                
                # --- Map local configurations to equivalent IBM POWER9 + V100 Node features ---
                # A single node of the datacenter contains 32 CPU cores, 4 V100 GPUs, and 512,000 MB RAM
                # Use predicted parallel fraction p to damp core mapping under Amdahl's Law
                core_fraction = (1.0 - p_llm) + p_llm * (float(tgt_cores) / float(tgt_total_threads))
                num_cores_req = core_fraction * 32.0
                
                num_gpus_req = 4.0 if (is_gpu and tgt_gpu) else 0.0
                
                # Use the VRAM/RAM predicted by p_and_ram_tuned_ministral scaled by node capacity fraction
                mem_req = (float(ram_llm) / float(tgt_ram_capacity)) * 512000.0
                
                # bound constraints
                num_cores_req = max(1.0, min(32.0, num_cores_req))
                mem_req = max(8.0, min(512000.0, mem_req))
                
                x_raw = np.array([[num_cores_req, num_gpus_req, mem_req]], dtype=np.float32)
                x_scaled = num_scaler.transform(x_raw)
                
                with torch.no_grad():
                    x_tensor = torch.tensor(x_scaled, dtype=torch.float32)
                    pred_scaled = model(x_tensor).numpy().item()
                    
                watts_pred_mlp = target_scaler.inverse_transform(np.array([[pred_scaled]]))[0, 0].item()
                
                # --- Scale the predicted baseline power to the target node using score ratios ---
                if is_gpu:
                    # Scale using GPU Geekbench OpenCL score ratio relative to baseline V100 score (85,000)
                    watts_scaled = watts_pred_mlp * (tgt_score / BASE_GPU_SCORE)
                else:
                    # Scale using CPU PassMark score ratio relative to baseline POWER9 score (32,000)
                    watts_scaled = watts_pred_mlp * (tgt_score / BASE_CPU_SCORE)
                
                # --- Cap the prediction between the target hardware physical boundaries (Idle and TDP) ---
                watts_pred_final = max(tgt_idle, min(tgt_tdp, watts_scaled))
                
                pairwise_runs.append({
                    "ref_cpu": ref_cpu,
                    "ref_gpu": ref_gpu,
                    "ref_cores": ref_cores,
                    "ref_watts": ref_watts,
                    "ref_score": ref_score,
                    "tgt_cpu": tgt_cpu,
                    "tgt_gpu": tgt_gpu,
                    "tgt_cores": tgt_cores,
                    "tgt_score": tgt_score,
                    "actual_watts": tgt_watts,
                    "pred_mlp_w": watts_pred_final
                })
                
        # Calculate error metrics
        actuals = [r["actual_watts"] for r in pairwise_runs]
        preds_mlp = [r["pred_mlp_w"] for r in pairwise_runs]
        mape_mlp = calculate_mape(actuals, preds_mlp)
        
        simulation_results.append({
            "benchmark_name": bench,
            "mape_mlp": mape_mlp,
            "combinations": pairwise_runs,
            "is_gpu": is_gpu
        })
        
        # Plot comparative errors
        plt.figure(figsize=(12, 6))
        sorted_runs = sorted(pairwise_runs, key=lambda x: x["pred_mlp_w"])
        
        ref_labels = [
            f"Ref: {get_short_label(r['ref_cpu'], r['ref_gpu'], r['ref_cores'], is_gpu)}\nTgt: {get_short_label(r['tgt_cpu'], r['tgt_gpu'], r['tgt_cores'], is_gpu)}"
            for r in sorted_runs
        ]
        
        actual_watts = [r["actual_watts"] for r in sorted_runs]
        mlp_watts = [r["pred_mlp_w"] for r in sorted_runs]
        
        x = np.arange(len(ref_labels))
        width = 0.35
        
        plt.bar(x - width/2, actual_watts, width, label='Measured Actual Power', color='teal')
        plt.bar(x + width/2, mlp_watts, width, label=f'System MLP Prediction (MAPE: {mape_mlp:.1f}%)', color='royalblue')
        
        plt.ylabel('Average Power (Watts)', fontsize=12)
        plt.title(f'System MLP Power Prediction Validation: {bench}', fontsize=12, fontweight='bold')
        plt.xticks(x, ref_labels, rotation=45, ha='right', fontsize=8)
        plt.legend(fontsize=10)
        plt.tight_layout()
        
        plot_path = BASE_DIR / f"{bench}_exhaustive_predictions.png"
        plt.savefig(plot_path)
        plt.close()
        print(f"📊 Saved power scaling plot to {plot_path}")
        
    # Output report
    report_path = BASE_DIR / "prediction_report.md"
    with open(report_path, "w", encoding="utf-8") as f:
        f.write("# 📈 Performance Power Prediction Simulation Report (System MLP)\n\n")
        f.write("This report validates the accuracy of the **ECEDiTS Local Orchestrator Bidding Agent** in predicting workload average power consumption (Watts) using the **System MLP (3 inputs: RAM, CPU cores, GPU cores)**. It performs an **exhaustive pairwise cross-validation**: for every workload, it treats each configuration in the dataset as the client reference, and predicts the target power using the trained MLP.\n\n")
        f.write("The hardware scores are dynamically extracted using the fine-tuned local **Score Agent** (`nikosvolos2003/hardware-extractor-tuned-ministral:latest`) matching entries in the PassMark and Nanoreview databases.\n\n")
        f.write("To bridge the gap between cluster-scale datacenter training data (IBM POWER9 AC922 nodes with 4x V100 GPUs) and local single-node targets, the local allocations are mapped to equivalent datacenter node utilization (scaled dynamically using the workload parallelizable fraction $p$ and peak RAM predicted by the **P & RAM Agent** `nikosvolos2003/p-and-ram-tuned-ministral:latest`), evaluated on the MLP, scaled by the score ratios, and bounded by target node TDP capacities.\n\n")
        
        f.write("## Summary Statistics Table (System MLP Validation)\n\n")
        f.write("| Workload Name | Target Type | Evaluated Combinations | System MLP MAPE |\n")
        f.write("| :--- | :---: | :---: | :---: |\n")
        for res in simulation_results:
            tgt_type = "GPU" if res['is_gpu'] else "CPU"
            f.write(f"| `{res['benchmark_name']}` | {tgt_type} | {len(res['combinations'])} | **{res['mape_mlp']:.1f}%** |\n")
            
        f.write("\n## Analytical Findings\n\n")
        for res in simulation_results:
            tgt_type = "GPU" if res['is_gpu'] else "CPU"
            f.write(f"### 🎯 Case Study: `{res['benchmark_name']}` ({tgt_type} Workload)\n\n")
            f.write(f"- **System MLP MAPE**: `{res['mape_mlp']:.1f}%`  \n\n")
            
            f.write("#### Permutations breakdown:\n\n")
            f.write("| Reference Config (Score) | Target Config (Score) | Actual Watts | Predicted (System MLP) |\n")
            f.write("| :--- | :--- | :---: | :---: |\n")
            for run in res["combinations"]:
                ref_lbl = f"{get_short_label(run['ref_cpu'], run['ref_gpu'], run['ref_cores'], res['is_gpu'])} ({run['ref_score']:,.0f})"
                tgt_lbl = f"{get_short_label(run['tgt_cpu'], run['tgt_gpu'], run['tgt_cores'], res['is_gpu'])} ({run['tgt_score']:,.0f})"
                f.write(f"| {ref_lbl} | {tgt_lbl} | {run['actual_watts']:.2f}W | {run['pred_mlp_w']:.2f}W |\n")
            
            f.write(f"\n![System MLP scaling curve chart for {res['benchmark_name']}]({res['benchmark_name']}_exhaustive_predictions.png)\n\n")
            f.write("---\n\n")
            
        f.write("### 💡 Strategic Conclusion\n\n")
        f.write("By resolving hardware configurations dynamically via the **Score Agent** and predicting power using the **System MLP** through a hardware-scaling bridge, the Local Orchestrator Bidding Agent aligns the prediction with physical boundaries (TDP) of the target machines. This simplifies the workflow while ensuring the predictions are physically correct on consumer hardware targets.\n")

    csv_out_path = BASE_DIR / "prediction_results_comparison.csv"
    csv_records = []
    for res in simulation_results:
        for run in res["combinations"]:
            csv_records.append({
                "benchmark_name": res["benchmark_name"],
                "reference_cpu": run["ref_cpu"],
                "reference_gpu": run["ref_gpu"],
                "reference_cores": run["ref_cores"],
                "reference_score": run["ref_score"],
                "reference_watts": run["ref_watts"],
                "target_cpu": run["tgt_cpu"],
                "target_gpu": run["tgt_gpu"],
                "target_cores": run["tgt_cores"],
                "target_score": run["tgt_score"],
                "actual_watts": run["actual_watts"],
                "predicted_mlp_w": run["pred_mlp_w"]
            })
    pd.DataFrame(csv_records).to_csv(csv_out_path, index=False)
    print(f"📊 Saved summary CSV to {csv_out_path}")
    print(f"\n✅ Simulation completed. Detailed report saved to {report_path}")

if __name__ == "__main__":
    main()
