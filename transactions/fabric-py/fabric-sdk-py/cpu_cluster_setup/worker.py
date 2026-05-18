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

def execute_workload(w_id):
    global status
    status = "busy"
    manager = multiprocessing.Manager()
    shared_data = manager.list()
    
    # Initialize psutil in the main process once before starting monitor
    psutil.cpu_percent(interval=None)

    monitor_proc = multiprocessing.Process(target=monitor_wrapper, args=(w_id, 10, shared_data), daemon=True)
    monitor_proc.start()

    start = time.time()
    client = docker.from_env()
    image_name = os.getenv("WORKLOAD_IMAGE", "pkrimitsas/knapsack-solver:latest")
    
    print(f"[{socket.gethostname()}] Running workload container: {image_name}", flush=True)
    try:
        try:
            client.images.get(image_name)
        except Exception:
            print(f"Local image '{image_name}' not found. Pulling...", flush=True)
            client.images.pull(image_name)

        container = client.containers.run(image_name, detach=True, remove=True)
        for line in container.logs(stream=True):
            print(line.decode().strip(), flush=True)
        
        container.wait()
    except Exception as e:
        print(f"Error running container: {e}")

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
def run_workload_endpoint(workload_id: str, background_tasks: BackgroundTasks):
    if status == "busy":
        return {"error": "Worker is busy"}
    background_tasks.add_task(execute_workload, workload_id)
    return {"message": f"Workload {workload_id} started"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=WORKER_PORT)
