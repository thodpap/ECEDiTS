import requests
import time
import socket
import psutil
import threading
import multiprocessing
import os
import subprocess
import docker
from fastapi import FastAPI, BackgroundTasks
import uvicorn

app = FastAPI()

FASTAPI_URL = os.getenv("ORCHESTRATOR_URL", "http://localhost:3000")
LOCAL_ORCHESTRATOR_URL = os.getenv("LOCAL_ORCHESTRATOR_URL", "http://localhost:8000")
CPU_MODEL = os.getenv("CPU_MODEL", "Unknown-CPU")
LOCATION = os.getenv("LOCATION", "Unknown-Location")
WORKER_PORT = int(os.getenv("WORKER_PORT", "8001"))

# Global status
status = "free"

def get_cpu_temp():
    try:
        temps = psutil.sensors_temperatures()
        if not temps:
            return 0.0
        for name in ['coretemp', 'cpu-thermal', 'soc_thermal']:
            if name in temps:
                return temps[name][0].current
        return list(temps.values())[0][0].current
    except Exception:
        return 0.0

def get_cpu_watts(cpu_util):
    base_power = 15.0 # Watts
    max_power = 65.0 # Watts
    return base_power + (max_power - base_power) * (cpu_util / 100.0)

def monitor_wrapper(w_id, interval, data_list):
    psutil.cpu_percent(interval=None)
    hostname = socket.gethostname()
    mem_info = psutil.virtual_memory()
    total_mem = mem_info.total // (1024 * 1024)
    cores = len(os.sched_getaffinity(0))

    while True:
        cpu_total = psutil.cpu_percent(interval=0)
        cpu_per_core = psutil.cpu_percent(interval=0, percpu=True)
        mem_sys = psutil.virtual_memory()
        cores_used = sum(cpu_per_core) / 100.0
        temp = get_cpu_temp()
        watts = get_cpu_watts(cpu_total)
        
        payload = {
            "workload_id": w_id,
            "watts": watts,
            "temp": temp,
            "cores_used": cores_used,
            "cpu_util": cpu_total,
            "mem_util": mem_sys.percent,
            # Static Detail Expansion
            "worker_hostname": hostname,
            "cpu_model": CPU_MODEL,
            "location": LOCATION,
            "total_cores": cores,
            "total_memory_mb": total_mem
        }
        data_list.append(payload)
        
        try:
            requests.post(f"{LOCAL_ORCHESTRATOR_URL}/log_metrics_history", params=payload)
        except:
            pass
        time.sleep(interval)

def execute_workload(w_id, workload_name=None):
    global status
    status = "busy"
    
    # Static results reporting for now if no real workload name provided
    if not workload_name:
        print(f"[{socket.gethostname()}] No workload name provided, running legacy mock...", flush=True)
        duration = 5.0
        avg_watts = 25.0
        avg_temp = 45.0
        avg_cores = 1.0
        avg_memory = 128.0
    else:
        print(f"[{socket.gethostname()}] Running REAL workload: {workload_name}", flush=True)
        # Determine path
        benchmark_type = "cpu" if CLUSTER_TYPE == "cpu" else "gpu"
        benchmark_path = f"benchmarks_extractors/{benchmark_type}/{workload_name}"
        
        # Set environment for benchmark
        env = os.environ.copy()
        env["BENCHMARK_NON_INTERACTIVE"] = "1"
        if CLUSTER_TYPE == "cpu":
            env["CUDA_VISIBLE_DEVICES"] = ""
        
        start_time = time.time()
        try:
            # Run the benchmark script directly
            cmd = [sys.executable, benchmark_path]
            print(f"Executing: {' '.join(cmd)}")
            result = subprocess.run(cmd, capture_output=True, text=True, env=env)
            print(result.stdout)
            if result.stderr:
                print(f"Errors: {result.stderr}")
        except Exception as e:
            print(f"Error executing benchmark: {e}")
        
        duration = time.time() - start_time
        
        # After monitor finishes, it saves a JSON in benchmarks_extractors/results/raw/...
        avg_watts = 0.0
        avg_temp = 0.0
        avg_cores = 0.0
        avg_memory = 0.0
        
        try:
            import glob
            import json
            results_dir = "benchmarks_extractors/results"
            json_files = glob.glob(f"{results_dir}/**/*.json", recursive=True)
            if json_files:
                latest_json = max(json_files, key=os.path.getmtime)
                with open(latest_json, "r") as f:
                    summary = json.load(f)
                    avg_watts = summary.get("average_watts", 0.0)
                    avg_temp = summary.get("average_cpu_temp", summary.get("average_gpu_temp", 0.0))
                    avg_memory = summary.get("peak_ram_mb", 0.0)
                    avg_cores = 1.0 
        except Exception as e:
            print(f"Error reading benchmark results: {e}")

    # Log results to Local Orchestrator
    try:
        requests.post(f"{LOCAL_ORCHESTRATOR_URL}/log_averages", params={
            "workload_id": w_id,
            "avg_watts": avg_watts,
            "avg_temp": avg_temp,
            "avg_cores": avg_cores,
            "duration": duration
        })
        
        # Also report to Global Orchestrator
        requests.post(f"{FASTAPI_URL}/workload-completion", params={
            "workload_id": w_id,
            "actual_watts": avg_watts,
            "actual_time": duration,
            "actual_memory": avg_memory
        })
    except Exception as e:
        print(f"Error reporting results: {e}")

    print(f"Workload {w_id} finished in {duration:.2f} seconds", flush=True)
    status = "free"

@app.get("/status")
def get_status():
    mem = psutil.virtual_memory()
    return {
        "status": status,
        "cpu_model": CPU_MODEL,
        "location": LOCATION,
        "hostname": socket.gethostname(),
        "total_cores": len(os.sched_getaffinity(0)),
        "total_memory_mb": mem.total // (1024 * 1024)
    }

@app.post("/run_workload/{workload_id}")
def run_workload_endpoint(workload_id: str, background_tasks: BackgroundTasks, workload_name: str = None):
    if status == "busy":
        return {"error": "Worker is busy"}
    background_tasks.add_task(execute_workload, workload_id, workload_name)
    return {"message": f"Workload {workload_id} started"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=WORKER_PORT)
