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
    def __init__(self, benchmark_name, interval=1):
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
        self.cpu_energy_sources = self._find_cpu_energy_sources()
        
        # Read the active core count from environment
        try:
            self.cores = int(os.environ.get("BENCHMARK_CORES", 1))
        except ValueError:
            self.cores = 1
        
    def _find_cpu_energy_sources(self):
        """Finds all distinct RAPL energy sources (Package, DRAM, etc.) without double-counting."""
        import glob
        sources = []
        if self.os_type != "Linux":
            return sources
            
        # RAPL paths
        rapl_base = "/sys/class/powercap/intel-rapl:*"
        for domain_path in glob.glob(rapl_base):
            energy_file = os.path.join(domain_path, "energy_uj")
            if os.path.exists(energy_file):
                with open(os.path.join(domain_path, "name"), "r") as f:
                    name = f.read().strip()
                sources.append({"path": energy_file, "name": name, "last_energy": None})
        
        # AMD Energy via hwmon
        for d in glob.glob("/sys/class/hwmon/hwmon*/name"):
            try:
                with open(d, "r") as f:
                    if f.read().strip() == "amd_energy":
                        hwmon_dir = os.path.dirname(d)
                        for energy_file in glob.glob(os.path.join(hwmon_dir, "energy*_input")):
                            label_file = energy_file.replace("input", "label")
                            label = "AMD Energy"
                            if os.path.exists(label_file):
                                with open(label_file, "r") as fl:
                                    label = fl.read().strip()
                            sources.append({"path": energy_file, "name": label, "last_energy": None})
            except Exception:
                pass
                
        return sources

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
                info["gpu"] = nvidia_info.split('\n')[0]
        except Exception:
            if platform.system() == "Darwin":
                try:
                    is_apple_silicon = subprocess.check_output(["sysctl", "-n", "hw.optional.arm64"]).decode().strip() == "1"
                    if is_apple_silicon:
                        info["gpu"] = "Apple Integrated GPU"
                except Exception:
                    pass
        
        return info

    def _get_power_linux(self):
        data = {"cpu_watts": 0.0, "gpu_watts": 0.0}
        total_cpu_joules_per_sec = 0.0
        current_time = time.time()
        
        # CPU Energy Calculation
        dt = current_time - (self._last_poll_time if hasattr(self, "_last_poll_time") else self.start_time)
        
        for src in self.cpu_energy_sources:
            try:
                with open(src["path"], "r") as f:
                    curr = float(f.read())
                
                if src["last_energy"] is not None:
                    delta_uj = curr - src["last_energy"]
                    if delta_uj < 0: delta_uj = 0 # Rollover
                    
                    joules = delta_uj / 1000000.0
                    if dt > 0:
                        total_cpu_joules_per_sec += joules / dt
                
                src["last_energy"] = curr
            except Exception:
                pass
        
        data["cpu_watts"] = total_cpu_joules_per_sec
        self._last_poll_time = current_time
        
        # GPU Power Calculation
        try:
            gpu_pwr = subprocess.check_output(["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"]).decode().strip()
            data["gpu_watts"] = sum(float(p) for p in gpu_pwr.split('\n'))
        except Exception:
            pass
            
        return data

    def _get_system_power_linux(self):
        try:
            import glob
            for battery in glob.glob("/sys/class/power_supply/BAT*"):
                status_path = os.path.join(battery, "status")
                if os.path.exists(status_path):
                    with open(status_path, "r") as f:
                        if f.read().strip() != "Discharging": continue
                
                power_path = os.path.join(battery, "power_now")
                if os.path.exists(power_path):
                    with open(power_path, "r") as f:
                        return float(f.read()) / 1000000.0
                
                voltage_path = os.path.join(battery, "voltage_now")
                current_path = os.path.join(battery, "current_now")
                if os.path.exists(voltage_path) and os.path.exists(current_path):
                    with open(voltage_path, "r") as fv, open(current_path, "r") as fc:
                        return (float(fv.read()) * float(fc.read())) / 1e12
        except Exception:
            pass
        return 0.0

    def _get_power_macos(self):
        try:
            cmd = ["sudo", "powermetrics", "-i", "1000", "-n", "1", "--samplers", "cpu_power,gpu_power"]
            output = subprocess.check_output(cmd).decode()
            res = {"cpu_watts": 0.0, "gpu_watts": 0.0, "system_watts": 0.0}
            for line in output.split("\n"):
                if "CPU Power:" in line: res["cpu_watts"] = float(line.split(":")[1].strip().replace("mW", "")) / 1000.0
                if "GPU Power:" in line: res["gpu_watts"] = float(line.split(":")[1].strip().replace("mW", "")) / 1000.0
                if "Combined Power" in line: res["system_watts"] = float(line.split(":")[1].strip().replace("mW", "")) / 1000.0
            return res
        except Exception:
            return {"cpu_watts": 0.0, "gpu_watts": 0.0, "system_watts": 0.0}

    def _get_cpu_temp(self):
        try:
            temps = psutil.sensors_temperatures()
            if not temps: return 0.0
            for name in ['k10temp', 'coretemp', 'cpu_thermal', 'nct6775', 'acpitz']:
                if name in temps and temps[name]: return temps[name][0].current
            for entries in temps.values():
                if entries: return entries[0].current
        except Exception: pass
        return 0.0

    def _get_gpu_temp(self):
        try:
            temp = subprocess.check_output(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"]).decode().strip()
            if temp: return float(temp.split('\n')[0])
        except Exception: pass
        return 0.0

    def _monitor_loop(self):
        process = psutil.Process(os.getpid())
        if self.os_type == "Linux": self._get_power_linux()
        
        while self.running:
            current_time = time.time()
            sample = {
                "timestamp": current_time - self.start_time, 
                "cpu_watts": 0.0, "gpu_watts": 0.0, "competitive_watts": 0.0, "system_watts": 0.0, "ram_mb": 0.0,
                "cpu_temp": self._get_cpu_temp(), "gpu_temp": self._get_gpu_temp()
            }
            
            try:
                mem_mb = process.memory_info().rss / (1024 * 1024)
                sample["ram_mb"] = mem_mb
                if mem_mb > self.peak_ram_mb: self.peak_ram_mb = mem_mb
            except Exception: pass

            if self.os_type == "Linux":
                pwr = self._get_power_linux()
                if self.target == "cpu":
                    sample["cpu_watts"] = pwr["cpu_watts"]
                    sample["competitive_watts"] = pwr["gpu_watts"]
                elif self.target == "gpu":
                    sample["gpu_watts"] = pwr["gpu_watts"]
                    sample["competitive_watts"] = pwr["cpu_watts"]
                else:
                    sample["cpu_watts"], sample["gpu_watts"] = pwr["cpu_watts"], pwr["gpu_watts"]
                sample["system_watts"] = self._get_system_power_linux()
            elif self.os_type == "Darwin":
                pwr = self._get_power_macos()
                if self.target == "cpu":
                    sample["cpu_watts"], sample["competitive_watts"] = pwr["cpu_watts"], pwr["gpu_watts"]
                elif self.target == "gpu":
                    sample["gpu_watts"], sample["competitive_watts"] = pwr["gpu_watts"], pwr["cpu_watts"]
                else:
                    sample["cpu_watts"], sample["gpu_watts"] = pwr["cpu_watts"], pwr["gpu_watts"]
                sample["system_watts"] = pwr["system_watts"]
            
            self.results.append(sample)
            time.sleep(self.interval)

    def start(self):
        print(f"\n[Monitor] Starting power monitoring for {self.benchmark_name}...")
        self.running = True
        self.start_time = time.time()
        self.thread = threading.Thread(target=self._monitor_loop)
        self.thread.start()

    def stop(self):
        self.running = False
        self.thread.join()
        duration = time.time() - self.start_time
        valid = self.results[1:] if len(self.results) > 1 else self.results
        
        avg_cpu = sum(r["cpu_watts"] for r in valid) / len(valid) if valid else 0
        avg_gpu = sum(r["gpu_watts"] for r in valid) / len(valid) if valid else 0
        avg_comp = sum(r["competitive_watts"] for r in valid) / len(valid) if valid else 0
        total_sig = avg_cpu + avg_gpu + avg_comp

        summary = {
            "benchmark_name": self.benchmark_name, 
            "cores": self.cores,
            "target": self.target, 
            "hardware": self.hardware_info,
            "duration_seconds": duration, 
            "pure_target_watts": avg_cpu if self.target == "cpu" else avg_gpu,
            "competitive_idle_watts": avg_comp, 
            "total_system_signature_watts": total_sig,
            "average_cpu_temp": sum(r["cpu_temp"] for r in valid) / len(valid) if valid else 0,
            "average_gpu_temp": sum(r["gpu_temp"] for r in valid) / len(valid) if valid else 0,
            "peak_ram_mb": self.peak_ram_mb, 
            "samples": self.results
        }
        
        results_dir = os.path.join(os.path.dirname(__file__), "results")
        os.makedirs(results_dir, exist_ok=True)
        cpu_name, gpu_name = self.hardware_info["cpu"], self.hardware_info["gpu"]
        safe_cpu = "".join([c if c.isalnum() else "_" for c in cpu_name])
        safe_gpu = "".join([c if c.isalnum() else "_" for c in gpu_name])
        hw_folder = f"{safe_cpu}__{safe_gpu}" if "Unknown" not in gpu_name else safe_cpu
        
        if self.target == "cpu":
            target_dir = os.path.join(results_dir, "raw", hw_folder, self.target, f"cores_{self.cores}")
        else:
            target_dir = os.path.join(results_dir, "raw", hw_folder, self.target)
            
        os.makedirs(target_dir, exist_ok=True)

        with open(os.path.join(target_dir, f"{self.benchmark_name}_results.json"), "w") as f:
            json.dump(summary, f, indent=4)
            
        print(f"\n[Monitor] Benchmark '{self.benchmark_name}' finished.")
        print(f"[Monitor] Pure {self.target.upper()} Power: {summary['pure_target_watts']:.2f}W")
        print(f"[Monitor] Total System Signature: {total_sig:.2f}W")
        return summary
