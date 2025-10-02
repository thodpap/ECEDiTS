import requests
import time
import socket
import psutil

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

def run_workload(duration=5):
    # """Dummy workload: burn CPU"""
    # print("🚀 Running workload for", duration, "seconds")
    # start_cpu = psutil.cpu_percent(interval=None)
    # start_mem = psutil.virtual_memory().percent

    # start_time = time.time()
    # while time.time() - start_time < duration:
    #     [x**2 for x in range(5000)]
    #     time.sleep(0.01)

    # end_cpu = psutil.cpu_percent(interval=None)
    # end_mem = psutil.virtual_memory().percent

    # print("✅ Workload finished")
    # return {
    #     "cpu_start": start_cpu,
    #     "cpu_end": end_cpu,
    #     "mem_start": start_mem,
    #     "mem_end": end_mem,
    #     "duration": duration
    # }
    return "I run the workload !"

def main():
    ip = socket.gethostname()
    print(f"📡 Node {ip} submitting bid...")

    cpu_model = CPU_MAP.get(ip, "Unknown-CPU")
    location = LOCATION_MAP.get(ip, "Unknown-Location")

    # Submit bid
    resp = requests.get(f"{FASTAPI_URL}/submitBids/{WORKLOAD_ID}",
                        params={"cpu": cpu_model, "ip": ip, "location": location})
    print("Bid response:", resp.text)

    # Poll auction result
    # while True:
    #     result = requests.get(f"{FASTAPI_URL}/getAuctionResult/{WORKLOAD_ID}",
    #                           params={"address": ip}).json()
    #     print("Auction result:", result["msg"])
    #     if "won" in result["msg"]:
    #         print("🎉 I'm the winner! Running workload...")
    #         results = run_workload()
    #         print("📊 Workload stats:", results)
    #         break
    #     elif "lost" in result["msg"]:
    #         print("😢 Lost auction. Exiting.")
    #         break
    #     time.sleep(2)

if __name__ == "__main__":
    main()
