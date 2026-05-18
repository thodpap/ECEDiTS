import requests
import time
import socket
import psutil
import threading
import multiprocessing
from find_price import find_price
import subprocess
import docker

FASTAPI_URL = "http://192.168.2.3:3000"  # for Docker Desktop. On Linux YOU NEED TO ADD YOUR IPV4 ADDRESS
WORKLOAD_ID = "workload123"

CPU_MAP = {
    "10.0.0.1": "Apple M2 Max 12 Core 3680 MHz",
    "10.0.0.2": "AMD Turion II N550 Dual-Core",
    "10.0.0.3": "12th Gen Intel Core i7-12650H",
}

LOCATION_MAP = {
    "10.0.0.1": "Paris",
    "10.0.0.2": "New York",
    "10.0.0.3": "Toronto",
}

def monitor_resources(interval=15):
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

        # Print snapshot
        print("=" * 80)
        print(f"[{socket.gethostname()}] Resource Snapshot (t+{uptime:.1f}s)")
        print(f"CPU Total: {cpu_total:.2f}% | User: {cpu_times.user:.1f}% | System: {cpu_times.system:.1f}% | Idle: {cpu_times.idle:.1f}%")
        print(f"CPU per core: {', '.join([f'{x:.1f}%' for x in cpu_per_core])}")
        print(f"Memory (process): {mem_proc:.2f} MB | Memory (system): {mem_sys.percent:.1f}% ({mem_sys.used/1e9:.2f} GB used)")
        print(f"Disk I/O Δ: Read {disk_read_delta:.2f} KB/s | Write {disk_write_delta:.2f} KB/s")
        print(f"Network I/O Δ: Sent {net_sent_delta:.2f} KB/s | Recv {net_recv_delta:.2f} KB/s")
        print(f"Threads: {process.num_threads()}")
        print(f"Estimated cost: ${estimated_cost:.6f}")
        print("=" * 80, flush=True)

        time.sleep(interval)


# def run_workload():
#     monitor_proc = multiprocessing.Process(target=monitor_resources, daemon=True)
#     monitor_proc.start()
#     start = time.time()
#     solution = solve()
#     total = time.time() - start
#     print(f"Solution took {total:.2f} seconds")
#     monitor_proc.terminate()

def run_workload():
    monitor_proc = multiprocessing.Process(target=monitor_resources, daemon=True)
    monitor_proc.start()

    start = time.time()

    client = docker.from_env()
    # TODO : make this be taken as an argument from the api instead of hard coding image
    image_name = "pkrimitsas/knapsack-solver:latest"

    print(f"[{socket.gethostname()}] Running workload container: {image_name}", flush=True)

    # Pull latest version to be safe
    client.images.pull(image_name)

    container = client.containers.run(image_name, detach=True, remove=True)
    for line in container.logs(stream=True):
        print(line.decode().strip(), flush=True)

    total = time.time() - start
    print(f"Workload finished in {total:.2f} seconds", flush=True)

    monitor_proc.terminate()

def main():
    ip = socket.gethostname()

    cpu_model = CPU_MAP.get(ip, "Unknown-CPU")
    location = LOCATION_MAP.get(ip, "Unknown-Location")

    # num_cores = psutil.cpu_count(logical=False)
    # mem_total_mb = psutil.virtual_memory().total / (1024 ** 2)  # in MB

    resp = requests.get(f"{FASTAPI_URL}/workloadInformation/{WORKLOAD_ID}").json()
    workload_type = resp.get("workload_type", "cpu").lower()
    if workload_type == "gpu":
        print(f"[Client {ip}] Skipping workload {WORKLOAD_ID}: requires GPU", flush=True)
        return

    client_cpu_model = resp["client_cpu"]
    client_time = resp["client_time"]

    total_price, watts_execution, execution_time = find_price(cpu_model, client_cpu_model, client_time, location)


    # Submit bid
    tagged_cpu_model = f"CPU::{cpu_model}"
    resp = requests.get(f"{FASTAPI_URL}/submitBids/{WORKLOAD_ID}",
                        params={
                            "ip": ip,
                            "cpu_model": tagged_cpu_model,
                            "location": location,
                            "total_price": total_price,
                            "watts_execution": watts_execution,
                            "execution_time": execution_time
                        }).json()

    # This will work since resp is returned only when bidding has ended
    if resp["auction_result"]["winner"] == ip:
        print(f"[Client {ip}] will now start running workload...", flush=True)
        run_workload()


if __name__ == "__main__":
    main()
