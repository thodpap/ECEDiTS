import os
import sys
import time
import subprocess
import threading
import json
import platform
import psutil
from datetime import datetime

class PowerMonitor:
    def __init__(self, benchmark_name, interval=10):
        self.benchmark_name = benchmark_name
        # Determine target component from name
        self.target = "cpu" if "cpu" in benchmark_name.lower() else "gpu" if "gpu" in benchmark_name.lower() else "all"
        self.interval = interval
        self.results = []
        self.running = False
        self.start_time = None
        self.end_time = None
        self.hardware_info = self._get_hardware_info()
        self.os_type = platform.system()
        self.peak_ram_mb = 0.0
        self.cpu_power_path = self._find_cpu_power_path()
        
    def _find_cpu_power_path(self):
        # 1. Try Intel/Generic RAPL
        rapl_paths = [
            "/sys/class/powercap/intel-rapl:0/energy_uj",
            "/sys/devices/virtual/powercap/intel-rapl/intel-rapl:0/energy_uj",
            "/sys/class/powercap/amd-rapl:0/energy_uj"
        ]
        for p in rapl_paths:
            if os.path.exists(p):
                return p
                
        # 2. Try AMD Energy via hwmon
        try:
            import glob
            for d in glob.glob("/sys/class/hwmon/hwmon*"):
                if os.path.exists(os.path.join(d, "name")):
                    with open(os.path.join(d, "name"), "r") as f:
                        name = f.read().strip()
                        if name == "amd_energy":
                            # Use package energy if available
                            energy_file = os.path.join(d, "energy1_input")
                            if os.path.exists(energy_file):
                                return energy_file
        except Exception:
            pass
            
        return None

    def _get_hardware_info(self):
        info = {
            "cpu": "Unknown CPU",
            "gpu": "Unknown GPU",
            "os": platform.system() + " " + platform.release()
        }
        
        # CPU Info
        try:
            if platform.system() == "Linux":
                with open("/proc/cpuinfo", "r") as f:
                    for line in f:
                        if "model name" in line:
                            info["cpu"] = line.split(":")[1].strip()
                            break
            elif platform.system() == "Darwin":
                info["cpu"] = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"]).decode().strip()
        except Exception:
            pass
            
        # GPU Info (NVIDIA)
        try:
            nvidia_info = subprocess.check_output(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"]).decode().strip()
            if nvidia_info:
                info["gpu"] = nvidia_info
        except Exception:
            # Apple Silicon GPU or other
            if platform.system() == "Darwin":
                try:
                    # Very basic check for Apple Silicon
                    is_apple_silicon = subprocess.check_output(["sysctl", "-n", "hw.optional.arm64"]).decode().strip() == "1"
                    if is_apple_silicon:
                        info["gpu"] = "Apple Integrated GPU"
                except Exception:
                    pass
        
        return info

    def _get_power_linux(self):
        power_data = {"cpu_watts": 0.0, "gpu_watts": 0.0, "other_watts": 0.0}
        
        # Try Intel RAPL
        rapl_path = "/sys/class/powercap/intel-rapl:0/energy_uj"
        if os.path.exists(rapl_path):
            try:
                with open(rapl_path, "r") as f:
                    energy_start = int(f.read())
                time.sleep(1) # Sample for 1 second for precision if needed, but we interval 10s
                # For a 10s interval, we'll just take the delta between intervals
                return energy_start # We'll handle delta in the loop
            except Exception:
                pass
        
        # Try NVIDIA GPU
        try:
            gpu_pwr = subprocess.check_output(["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"]).decode().strip()
            power_data["gpu_watts"] = float(gpu_pwr)
        except Exception:
            pass
            
        return power_data

    def _get_power_macos(self):
        # powermetrics requires sudo. We'll try to run it and parse.
        # This is a bit complex as it returns a lot of info.
        try:
            cmd = ["sudo", "powermetrics", "-i", "1000", "-n", "1", "--samplers", "cpu_power,gpu_power"]
            output = subprocess.check_output(cmd).decode()
            
            res = {"cpu_watts": 0.0, "gpu_watts": 0.0}
            for line in output.split("\n"):
                if "CPU Power:" in line:
                    res["cpu_watts"] = float(line.split(":")[1].strip().replace("mW", "")) / 1000.0
                if "GPU Power:" in line:
                    res["gpu_watts"] = float(line.split(":")[1].strip().replace("mW", "")) / 1000.0
            return res
        except Exception:
            return {"cpu_watts": 0.0, "gpu_watts": 0.0}

    def _get_cpu_temp(self):
        try:
            temps = psutil.sensors_temperatures()
            if not temps: return 0.0
            for name in ['k10temp', 'coretemp', 'cpu_thermal', 'nct6775', 'acpitz']:
                if name in temps and temps[name]:
                    return temps[name][0].current
            for name, entries in temps.items():
                if entries:
                    return entries[0].current
        except Exception:
            pass
        return 0.0

    def _get_gpu_temp(self):
        try:
            temp = subprocess.check_output(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"]).decode().strip()
            if temp:
                return float(temp.split('\n')[0])
        except Exception:
            pass
        return 0.0

    def _monitor_loop(self):
        last_rapl_energy = None
        last_rapl_time = None
        process = psutil.Process(os.getpid())
        
        while self.running:
            sample = {
                "timestamp": time.time() - self.start_time, 
                "cpu_watts": 0.0, 
                "gpu_watts": 0.0,
                "cpu_temp": self._get_cpu_temp(),
                "gpu_temp": self._get_gpu_temp()
            }
            
            # Track Process Memory in MB
            try:
                mem_mb = process.memory_info().rss / (1024 * 1024)
                if mem_mb > self.peak_ram_mb:
                    self.peak_ram_mb = mem_mb
            except Exception:
                pass

            if self.os_type == "Linux":
                # CPU Power via RAPL or amd_energy
                if self.cpu_power_path and (self.target == "cpu" or self.target == "all"):
                    try:
                        with open(self.cpu_power_path, "r") as f:
                            current_energy = int(f.read())
                        current_time = time.time()
                        if last_rapl_energy is not None:
                            # Watts = Joules / Seconds
                            joules = (current_energy - last_rapl_energy) / 1000000.0
                            seconds = current_time - last_rapl_time
                            # Sanity check for div by zero and crazy values
                            if seconds > 0:
                                sample["cpu_watts"] = joules / seconds
                        last_rapl_energy = current_energy
                        last_rapl_time = current_time
                    except Exception as e:
                        if not hasattr(self, "_cpu_warned"):
                            print(f"[Monitor] Warning: Could not read CPU power ({e}). Try running 'fix_permissions.sh'.")
                            self._cpu_warned = True
                
                # NVIDIA GPU
                if self.target == "gpu" or self.target == "all":
                    try:
                        gpu_pwr = subprocess.check_output(["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"]).decode().strip()
                        sample["gpu_watts"] = float(gpu_pwr)
                    except Exception:
                        pass
                    
            elif self.os_type == "Darwin":
                pwr = self._get_power_macos()
                sample["cpu_watts"] = pwr["cpu_watts"] if (self.target == "cpu" or self.target == "all") else 0.0
                sample["gpu_watts"] = pwr["gpu_watts"] if (self.target == "gpu" or self.target == "all") else 0.0
            
            self.results.append(sample)
            time.sleep(self.interval)

    def start(self):
        print(f"\n[Monitor] Starting power monitoring for {self.benchmark_name}...")
        print(f"[Monitor] Hardware: CPU: {self.hardware_info['cpu']}, GPU: {self.hardware_info['gpu']}")
        self.running = True
        self.start_time = time.time()
        self.thread = threading.Thread(target=self._monitor_loop)
        self.thread.start()

    def stop(self):
        self.running = False
        self.end_time = time.time()
        self.thread.join()
        duration = self.end_time - self.start_time
        
        avg_cpu = sum(r["cpu_watts"] for r in self.results) / len(self.results) if self.results else 0
        avg_gpu = sum(r["gpu_watts"] for r in self.results) / len(self.results) if self.results else 0
        avg_cpu_temp = sum(r.get("cpu_temp", 0) for r in self.results) / len(self.results) if self.results else 0
        avg_gpu_temp = sum(r.get("gpu_temp", 0) for r in self.results) / len(self.results) if self.results else 0
        
        summary = {
            "benchmark_name": self.benchmark_name,
            "hardware": self.hardware_info,
            "duration_seconds": duration,
            "average_cpu_watts": avg_cpu,
            "average_gpu_watts": avg_gpu,
            "total_average_watts": avg_cpu + avg_gpu,
            "average_cpu_temp": avg_cpu_temp,
            "average_gpu_temp": avg_gpu_temp,
            "peak_ram_mb": self.peak_ram_mb,
            "samples": self.results
        }
        
        results_dir = os.path.join(os.path.dirname(__file__), "results")
        os.makedirs(results_dir, exist_ok=True)
        
        # Create a subfolder for the specific hardware (CPU + GPU if available)
        cpu_name = self.hardware_info.get("cpu", "UnknownCPU")
        gpu_name = self.hardware_info.get("gpu", "UnknownGPU")
        
        safe_cpu = "".join([c if c.isalnum() else "_" for c in cpu_name])
        safe_gpu = "".join([c if c.isalnum() else "_" for c in gpu_name])
        
        if gpu_name != "Unknown GPU" and gpu_name != "UnknownGPU":
            hardware_folder = f"{safe_cpu}__{safe_gpu}"
        else:
            hardware_folder = safe_cpu

        hardware_dir = os.path.join(results_dir, "raw", hardware_folder)
        os.makedirs(hardware_dir, exist_ok=True)

        # Save JSON result
        output_path = os.path.join(hardware_dir, f"{self.benchmark_name}_results.json")
        with open(output_path, "w") as f:
            json.dump(summary, f, indent=4)
            
        # Save to a unique individual CSV to avoid Git merge conflicts
        # Format: raw/<cpu_model>/<benchmark>_<timestamp>.csv
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_csv_name = f"{self.benchmark_name}_{timestamp_str}.csv"
        csv_path = os.path.join(hardware_dir, unique_csv_name)
        
        import csv
        with open(csv_path, mode='w', newline='') as f:
            writer = csv.writer(f)
            # Write header for this individual run
            writer.writerow(["benchmark_name", "cpu_model", "gpu_model", "time_taken_s", "average_watts", "average_cpu_temp", "average_gpu_temp", "peak_ram_mb", "watts_history", "cpu_temp_history", "gpu_temp_history"])
            
            # watts_history is a semicolon-separated list of total watts per interval sample
            watts_history = [round(r["cpu_watts"] + r["gpu_watts"], 2) for r in self.results]
            history_str = ";".join(map(str, watts_history))
            
            cpu_temp_history = [round(r.get("cpu_temp", 0), 2) for r in self.results]
            cpu_temp_str = ";".join(map(str, cpu_temp_history))
            
            gpu_temp_history = [round(r.get("gpu_temp", 0), 2) for r in self.results]
            gpu_temp_str = ";".join(map(str, gpu_temp_history))
            
            writer.writerow([
                self.benchmark_name,
                self.hardware_info["cpu"],
                self.hardware_info["gpu"],
                f"{duration:.2f}",
                f"{avg_cpu + avg_gpu:.2f}",
                f"{avg_cpu_temp:.2f}",
                f"{avg_gpu_temp:.2f}",
                f"{self.peak_ram_mb:.2f}",
                history_str,
                cpu_temp_str,
                gpu_temp_str
            ])

        print(f"\n[Monitor] Benchmark '{self.benchmark_name}' finished.")
        print(f"[Monitor] Total Time: {duration:.2f}s")
        print(f"[Monitor] Avg CPU Power: {avg_cpu:.2f}W (Temp: {avg_cpu_temp:.1f}°C)")
        print(f"[Monitor] Avg GPU Power: {avg_gpu:.2f}W (Temp: {avg_gpu_temp:.1f}°C)")
        print(f"[Monitor] Peak RAM Used: {self.peak_ram_mb:.2f} MB")
        print(f"[Monitor] Results saved to: {output_path} and {csv_path}")
        return summary
