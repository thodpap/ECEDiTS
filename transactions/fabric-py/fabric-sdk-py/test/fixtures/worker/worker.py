import requests
import time
import socket
import psutil
from solver import solve
from vrpSolver import solve_vrp

FASTAPI_URL = "http://host.docker.internal:3000"  # for Docker Desktop. On Linux use host IP.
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

def run_workload():
    start = time.time()
    solve()
    total = time.time() - start
    print(f"Solution took {total} seconds")

def main():
    ip = socket.gethostname()

    cpu_model = CPU_MAP.get(ip, "Unknown-CPU")
    location = LOCATION_MAP.get(ip, "Unknown-Location")

    # Submit bid
    resp = requests.get(f"{FASTAPI_URL}/submitBids/{WORKLOAD_ID}",
                        params={"cpu": cpu_model, "ip": ip, "location": location}).json()

    # This will work since resp is returned only when bidding has ended
    if resp["auction_result"]["winner"] == ip:
        print(f"[Client {ip}] will now start running workload...")
        run_workload()


if __name__ == "__main__":
    main()
