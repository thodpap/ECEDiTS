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
from docker.types import DeviceRequest
from docker.errors import ImageNotFound

app = FastAPI()

FASTAPI_URL = os.getenv("ORCHESTRATOR_URL", "http://localhost:3000")
LOCAL_ORCHESTRATOR_URL = os.getenv("LOCAL_ORCHESTRATOR_URL", "http://localhost:8000")
GPU_MODEL_OVERRIDE = os.getenv("GPU_MODEL", "")
LOCATION = os.getenv("LOCATION", "Unknown-Location")
WORKER_PORT = int(os.getenv("WORKER_PORT", "8002"))

# Global status
status = "free"

def get_gpu_name() -> str:
    """Read the primary GPU name from nvidia-smi when available."""
    if GPU_MODEL_OVERRIDE:
        return GPU_MODEL_OVERRIDE
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        first_gpu = out.strip().splitlines()[0].strip()
        return first_gpu if first_gpu else "Unknown-GPU"
    except Exception:
        return "Unknown-GPU"

def get_gpu_metrics() -> dict:
    """Return a compact GPU telemetry snapshot from nvidia-smi."""
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        util, mem_used, mem_total, temp, power = [x.strip() for x in out.split(",")][:5]
        return {
            "available": True,
            "util": float(util),
            "mem_used": float(mem_used),
            "mem_total": float(mem_total),
            "temp": float(temp),
            "power": float(power),
        }
    except Exception:
        return {"available": False}

def monitor_wrapper(w_id, interval, data_list):
    psutil.cpu_percent(interval=None)
    hostname = socket.gethostname()
    mem_info = psutil.virtual_memory()
    total_mem = mem_info.total // (1024 * 1024)
    cores = len(os.sched_getaffinity(0))
    gpu_name = get_gpu_name()

    while True:
        cpu_total = psutil.cpu_percent(interval=0)
        cpu_per_core = psutil.cpu_percent(interval=0, percpu=True)
        mem_sys = psutil.virtual_memory()
        cores_used = sum(cpu_per_core) / 100.0
        
        gpu = get_gpu_metrics()
        temp = gpu['temp'] if gpu['available'] else 0.0
        watts = gpu['power'] if gpu['available'] else 0.0
        gpu_mem_total = gpu.get('mem_total', 0) if gpu['available'] else 0
        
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
            "gpu_model": gpu_name,
            "location": LOCATION,
            "total_cores": cores,
            "total_memory_mb": total_mem,
            "gpu_total_memory_mb": gpu_mem_total
        }
        data_list.append(payload)
        
        try:
            requests.post(f"{LOCAL_ORCHESTRATOR_URL}/log_metrics_history", params=payload)
        except:
            pass
        time.sleep(interval)

def execute_workload(w_id):
    global status
    status = "busy"
    manager = multiprocessing.Manager()
    shared_data = manager.list()
    monitor_interval = float(os.getenv("GPU_MONITOR_INTERVAL_SECONDS", "10.0"))
    
    # Initialize psutil in the main process once before starting monitor
    psutil.cpu_percent(interval=None)

    monitor_proc = multiprocessing.Process(
        target=monitor_wrapper,
        args=(w_id, monitor_interval, shared_data),
        daemon=True,
    )
    monitor_proc.start()

    start = time.time()
    client = docker.from_env()
    image_name = os.getenv("WORKLOAD_IMAGE", "ecedits/gpu-workload:latest")

    print(f"[{socket.gethostname()}] Running workload container: {image_name}", flush=True)

    try:
        try:
            client.images.get(image_name)
        except ImageNotFound:
            print(f"Local image '{image_name}' not found. Pulling...", flush=True)
            client.images.pull(image_name)

        run_kwargs = {
            "detach": True,
            "remove": True,
            "device_requests": [DeviceRequest(count=-1, capabilities=[["gpu"]])],
            "environment": {
                "GPU_WORKLOAD_SECONDS": os.getenv("GPU_WORKLOAD_SECONDS", "30"),
                "GPU_WORKLOAD_MATRIX_SIZE": os.getenv("GPU_WORKLOAD_MATRIX_SIZE", "6144"),
                "GPU_WARMUP_ITERS": os.getenv("GPU_WARMUP_ITERS", "4"),
                "GPU_BLOCK_ITERS": os.getenv("GPU_BLOCK_ITERS", "8"),
            },
        }

        container = client.containers.run(image_name, **run_kwargs)
        for line in container.logs(stream=True):
            print(line.decode().strip(), flush=True)

        container.wait()
    except Exception as exc:
        print(f"Failed to run workload container: {exc}")
    finally:
        duration = time.time() - start
        monitor_proc.terminate()
        
        if shared_data:
            avg_watts = sum(s['watts'] for s in shared_data) / len(shared_data)
            avg_temp = sum(s['temp'] for s in shared_data) / len(shared_data)
            avg_cores = sum(s['cores_used'] for s in shared_data) / len(shared_data)
            
            try:
                requests.post(f"{LOCAL_ORCHESTRATOR_URL}/log_averages", params={
                    "workload_id": w_id,
                    "avg_watts": avg_watts,
                    "avg_temp": avg_temp,
                    "avg_cores": avg_cores,
                    "duration": duration
                })
            except Exception as e:
                print(f"Error logging averages: {e}")

        print(f"Workload finished in {duration:.2f} seconds", flush=True)
        status = "free"

CPU_MODEL = os.getenv("CPU_MODEL", "Unknown-CPU")

@app.get("/status")
def get_status():
    mem = psutil.virtual_memory()
    gpu = get_gpu_metrics()
    return {
        "status": status,
        "cpu_model": CPU_MODEL,
        "gpu_model": get_gpu_name(),
        "location": LOCATION,
        "hostname": socket.gethostname(),
        "total_cores": len(os.sched_getaffinity(0)),
        "total_memory_mb": mem.total // (1024 * 1024),
        "gpu_total_memory_mb": gpu.get("mem_total", 0) if gpu.get("available") else 0
    }

@app.post("/run_workload/{workload_id}")
def run_workload_endpoint(workload_id: str, background_tasks: BackgroundTasks):
    if status == "busy":
        return {"error": "Worker is busy"}
    background_tasks.add_task(execute_workload, workload_id)
    return {"message": f"Workload {workload_id} started"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=WORKER_PORT)
