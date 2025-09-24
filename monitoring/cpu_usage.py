import psutil
import time
import csv
import os

RAPL_PATH = "/sys/class/powercap/intel-rapl:0/energy_uj"

def read_rapl_energy():
    """Read energy in microjoules from Intel RAPL interface"""
    try:
        with open(RAPL_PATH, "r") as f:
            return int(f.read().strip())
    except FileNotFoundError:
        return None  # Not supported on this system

def monitor_cpu(log_file="cpu_usage.csv", interval=2, duration=30):
    with open(log_file, mode="w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(["timestamp", "cpu_percent", "memory_percent", "cpu_watts"])

        prev_energy = read_rapl_energy()
        prev_time = time.time()

        start_time = time.time()
        while time.time() - start_time < duration:
            cpu_percent = psutil.cpu_percent(interval=1)
            mem_percent = psutil.virtual_memory().percent
            ts = time.strftime("%Y-%m-%d %H:%M:%S")

            # Compute Watts if RAPL available
            curr_energy = read_rapl_energy()
            curr_time = time.time()
            watts = None
            if prev_energy is not None and curr_energy is not None:
                delta_e = (curr_energy - prev_energy) / 1e6  # µJ → J
                delta_t = curr_time - prev_time
                watts = delta_e / delta_t if delta_t > 0 else 0.0

            prev_energy, prev_time = curr_energy, curr_time

            watts_str = f"{watts:.2f}" if watts is not None else "N/A"
            print(f"{ts} | CPU: {cpu_percent}% | MEM: {mem_percent}% | CPU Power: {watts_str} W")
            writer.writerow([ts, cpu_percent, mem_percent, watts])

            time.sleep(interval - 1)  # psutil.cpu_percent already waited 1 sec

monitor_cpu()


