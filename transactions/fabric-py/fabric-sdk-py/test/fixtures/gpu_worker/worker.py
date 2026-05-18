import requests
import time
import socket
import psutil
import threading
import multiprocessing
from find_price import find_price
import subprocess
import docker
import os
from docker.types import DeviceRequest
from docker.errors import ImageNotFound

FASTAPI_URL = os.getenv("FASTAPI_URL", "http://host.docker.internal:3000")
WORKLOAD_ID = os.getenv("WORKLOAD_ID", "workload123")


def get_gpu_name() -> str:
    """Read the primary GPU name from nvidia-smi when available."""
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


def monitor_resources(interval=10):
    process = psutil.Process()
    start_time = time.time()

    # Initialize cpu_percent baseline
    psutil.cpu_percent(interval=None)
    process.cpu_percent(interval=None)

    prev_disk = psutil.disk_io_counters()
    prev_net = psutil.net_io_counters()

    while True:
        # CPU usage
        cpu_total = psutil.cpu_percent(interval=0)
        cpu_per_core = psutil.cpu_percent(interval=0, percpu=True)
        cpu_times = psutil.cpu_times_percent(interval=0)

        # Memory usage
        mem_sys = psutil.virtual_memory()
        mem_proc = process.memory_info().rss / (1024 * 1024)
        gpu = get_gpu_metrics()

        # Disk I/O deltas
        disk = psutil.disk_io_counters()
        disk_read_delta = (disk.read_bytes - prev_disk.read_bytes) / 1024
        disk_write_delta = (disk.write_bytes - prev_disk.write_bytes) / 1024
        prev_disk = disk

        # Network I/O deltas
        net = psutil.net_io_counters()
        net_sent_delta = (net.bytes_sent - prev_net.bytes_sent) / 1024
        net_recv_delta = (net.bytes_recv - prev_net.bytes_recv) / 1024
        prev_net = net

        uptime = time.time() - start_time

        # Simple cost estimate
        cpu_cost = 0.00005
        mem_cost = 0.00001
        estimated_cost = (cpu_total * cpu_cost + mem_proc * mem_cost) * uptime

        if gpu["available"]:
            print(
                f"[{socket.gethostname()}] t+{uptime:.0f}s "
                f"cpu={cpu_total:.1f}% mem={mem_sys.percent:.1f}% proc={mem_proc:.0f}MB "
                f"gpu={gpu['util']:.1f}% vram={gpu['mem_used']:.0f}/{gpu['mem_total']:.0f}MB "
                f"temp={gpu['temp']:.0f}C pwr={gpu['power']:.1f}W "
                f"io={disk_read_delta:.0f}/{disk_write_delta:.0f}KB "
                f"net={net_recv_delta:.0f}/{net_sent_delta:.0f}KB cost=${estimated_cost:.6f}",
                flush=True,
            )
        else:
            print(
                f"[{socket.gethostname()}] t+{uptime:.0f}s "
                f"cpu={cpu_total:.1f}% mem={mem_sys.percent:.1f}% proc={mem_proc:.0f}MB "
                f"gpu=n/a io={disk_read_delta:.0f}/{disk_write_delta:.0f}KB "
                f"net={net_recv_delta:.0f}/{net_sent_delta:.0f}KB cost=${estimated_cost:.6f}",
                flush=True,
            )

        time.sleep(interval)




def run_workload():
    monitor_interval = float(os.getenv("GPU_MONITOR_INTERVAL_SECONDS", "1.0"))
    monitor_proc = multiprocessing.Process(
        target=monitor_resources,
        args=(monitor_interval,),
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
            print(f"Using local workload image: {image_name}", flush=True)
        except ImageNotFound:
            print(
                f"Local image '{image_name}' not found. "
                "Build it first with api/test_gpu_workflow.sh.",
                flush=True,
            )
            return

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

        print(
            f"[{socket.gethostname()}] Monitor every {monitor_interval:.1f}s | "
            f"workload env={run_kwargs['environment']}",
            flush=True,
        )

        # Forward GPU devices to the nested workload container.
        container = client.containers.run(image_name, **run_kwargs)
        for line in container.logs(stream=True):
            print(line.decode().strip(), flush=True)

        status = container.wait()
        status_code = int(status.get("StatusCode", 1))
        total = time.time() - start

        if status_code != 0:
            print(
                f"Workload container exited with status {status_code}. "
                "Check workload image content and CUDA setup.",
                flush=True,
            )
            return

        print(f"Workload finished in {total:.2f} seconds", flush=True)
    except Exception as exc:
        print(
            f"Failed to run workload container: {exc}. "
            "Verify Docker GPU runtime and workload image.",
            flush=True,
        )
    finally:
        monitor_proc.terminate()

def main():
    ip = socket.gethostname()

    gpu_model = get_gpu_name()
    location = os.getenv("LOCATION", "Unknown-Location")

    # num_cores = psutil.cpu_count(logical=False)
    # mem_total_mb = psutil.virtual_memory().total / (1024 ** 2)  # in MB

    resp = requests.get(f"{FASTAPI_URL}/workloadInformation/{WORKLOAD_ID}").json()
    workload_type = resp.get("workload_type", "cpu").lower()
    if workload_type != "gpu":
        print(f"[Client {ip}] Skipping workload {WORKLOAD_ID}: does not request GPU", flush=True)
        return

    client_reference_model = resp["client_cpu"]
    client_time = resp["client_time"]

    try:
        total_price, watts_execution, execution_time = find_price(
            gpu_model,
            client_reference_model,
            client_time,
            location,
        )
    except Exception as exc:
        # Fallback so bidding still happens if score extraction/model pipeline fails.
        execution_time = float(client_time)
        watts_execution = 0.25
        total_price = execution_time * watts_execution * 0.30
        print(
            f"[Client {ip}] Price extraction failed ({exc}). "
            f"Using fallback price={total_price:.4f}",
            flush=True,
        )

    print(
        f"[Client {ip}] Bid details: model={gpu_model}, location={location}, "
        f"Watts={watts_execution:.4f}, exec_time={execution_time:.2f}, total={total_price:.4f}",
        flush=True,
    )


    # Submit bid
    tagged_gpu_model = f"GPU::{gpu_model}"
    resp = requests.get(f"{FASTAPI_URL}/submitBids/{WORKLOAD_ID}",
                        params={
                            "ip": ip,
                            # Backend field name remains cpu_model for compatibility.
                            "cpu_model": tagged_gpu_model,
                            "location": location,
                            "total_price": total_price,
                            "watts_execution": watts_execution,
                            "execution_time": execution_time
                        }).json()

    print(
        f"[Client {ip}] Bid response: {resp.get('server_response', 'unknown')} | "
        f"Result: {resp.get('auction_result', {}).get('msg', 'n/a')}",
        flush=True,
    )

    # This will work since resp is returned only when bidding has ended
    if resp["auction_result"]["winner"] == ip:
        print(f"[Client {ip}] will now start running workload...", flush=True)
        run_workload()


if __name__ == "__main__":
    main()
