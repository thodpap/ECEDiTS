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
    def __init__(self, benchmark_name, interval=20):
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
                    if delta_uj < 0:
                        delta_uj = 0  # Rollover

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
            gpu_pwr = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"]
            ).decode().strip()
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
                        if f.read().strip() != "Discharging":
                            continue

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
                if "CPU Power:" in line:
                    res["cpu_watts"] = float(line.split(":")[1].strip().replace("mW", "")) / 1000.0
                if "GPU Power:" in line:
                    res["gpu_watts"] = float(line.split(":")[1].strip().replace("mW", "")) / 1000.0
                if "Combined Power" in line:
                    res["system_watts"] = float(line.split(":")[1].strip().replace("mW", "")) / 1000.0
            return res
        except Exception:
            return {"cpu_watts": 0.0, "gpu_watts": 0.0, "system_watts": 0.0}

    def _get_cpu_temp(self):
        try:
            temps = psutil.sensors_temperatures()
            if not temps:
                return 0.0
            for name in ['k10temp', 'coretemp', 'cpu_thermal', 'nct6775', 'acpitz']:
                if name in temps and temps[name]:
                    return temps[name][0].current
            for entries in temps.values():
                if entries:
                    return entries[0].current
        except Exception:
            pass
        return 0.0

    def _get_gpu_temp(self):
        try:
            temp = subprocess.check_output(
                ["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"]
            ).decode().strip()
            if temp:
                return float(temp.split('\n')[0])
        except Exception:
            pass
        return 0.0

    def _estimate_cpu_tdp(self, cpu_name: str) -> float:
        cpu_lower = cpu_name.lower()
        if "threadripper" in cpu_lower: return 280.0
        if "epyc" in cpu_lower: return 240.0
        if "xeon" in cpu_lower: return 165.0
        if "ryzen 9" in cpu_lower: return 170.0
        if "ryzen 7" in cpu_lower: return 105.0
        if "ryzen 5" in cpu_lower: return 65.0
        if "core i9" in cpu_lower: return 125.0
        if "core i7" in cpu_lower: return 95.0
        if "core i5" in cpu_lower: return 65.0
        if any(x in cpu_lower for x in ["m1", "m2", "m3", "m4"]): return 30.0
        if any(x in cpu_lower for x in ["u-series", "h-series", "hs-series", "laptop", "mobile"]): return 35.0
        return 65.0

    def _estimate_cpu_power(self) -> float:
        try:
            util = psutil.cpu_percent(interval=None)
            cpu_name = self.hardware_info.get("cpu", "Unknown CPU")
            tdp = self._estimate_cpu_tdp(cpu_name)
            idle_power = max(8.0, tdp * 0.1)
            power = idle_power + (tdp - idle_power) * (util / 100.0)
            return round(power, 2)
        except Exception:
            return 15.0

    def _estimate_gpu_power(self) -> float:
        try:
            gpu_name = self.hardware_info.get("gpu", "Unknown GPU")
            gpu_lower = gpu_name.lower()
            if "rtx 4090" in gpu_lower or "rtx 3090" in gpu_lower:
                tdp = 450.0
            elif "rtx 4080" in gpu_lower or "rtx 3080" in gpu_lower:
                tdp = 320.0
            elif "rtx 4070" in gpu_lower or "rtx 3070" in gpu_lower or "5070" in gpu_lower:
                tdp = 220.0
            elif "rtx 4060" in gpu_lower or "rtx 3060" in gpu_lower or "5060" in gpu_lower:
                tdp = 115.0
            elif "a100" in gpu_lower or "h100" in gpu_lower:
                tdp = 350.0
            elif "laptop" in gpu_lower or "mobile" in gpu_lower:
                tdp = 60.0
            else:
                tdp = 150.0

            power = tdp * 0.8 if self.target == "gpu" else tdp * 0.15
            return round(power, 2)
        except Exception:
            return 30.0

    def _monitor_loop(self):
        process = psutil.Process(os.getpid())
        # Initialize energy baseline before loop
        if self.os_type == "Linux":
            self._get_power_linux()

        while self.running:
            try:
                current_time = time.time()
                sample = {
                    "timestamp": round(current_time - self.start_time, 3),
                    "cpu_watts": 0.0,
                    "gpu_watts": 0.0,
                    "competitive_watts": 0.0,
                    "system_watts": 0.0,
                    "ram_mb": 0.0,
                    "cpu_temp": self._get_cpu_temp(),
                    "gpu_temp": self._get_gpu_temp(),
                }

                # RAM usage
                try:
                    mem_mb = process.memory_info().rss / (1024 * 1024)
                    sample["ram_mb"] = mem_mb
                    if mem_mb > self.peak_ram_mb:
                        self.peak_ram_mb = mem_mb
                except Exception:
                    pass

                # Power readings
                if self.os_type == "Linux":
                    pwr = self._get_power_linux()
                    sample["cpu_watts"] = pwr["cpu_watts"]
                    sample["gpu_watts"] = pwr["gpu_watts"]
                    sample["system_watts"] = self._get_system_power_linux()
                elif self.os_type == "Darwin":
                    pwr = self._get_power_macos()
                    sample["cpu_watts"] = pwr["cpu_watts"]
                    sample["gpu_watts"] = pwr["gpu_watts"]
                    sample["system_watts"] = pwr["system_watts"]

                # Fallback estimations if physical readings returned 0
                if sample["cpu_watts"] == 0.0:
                    sample["cpu_watts"] = self._estimate_cpu_power()
                if sample["gpu_watts"] == 0.0:
                    sample["gpu_watts"] = self._estimate_gpu_power()

                # Competitive wattage (the other component's draw)
                if self.target == "cpu":
                    sample["competitive_watts"] = sample["gpu_watts"]
                elif self.target == "gpu":
                    sample["competitive_watts"] = sample["cpu_watts"]

                self.results.append(sample)
                print(f"[Monitor] Sample #{len(self.results)} @ t={sample['timestamp']:.1f}s | "
                      f"CPU={sample['cpu_watts']:.1f}W  GPU={sample['gpu_watts']:.1f}W  "
                      f"RAM={sample['ram_mb']:.1f}MB  CPU_T={sample['cpu_temp']:.1f}°C  GPU_T={sample['gpu_temp']:.1f}°C")

            except Exception as e:
                print(f"[Monitor] WARNING: Sampling error (sample skipped): {e}")

            finally:
                # Always sleep, even if sampling failed — keeps cadence consistent
                time.sleep(self.interval)

    def start(self):
        print(f"\n[Monitor] Starting power monitoring for '{self.benchmark_name}' (interval={self.interval}s)...")
        self.running = True
        self.start_time = time.time()
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        self.thread.join()
        duration = time.time() - self.start_time

        # Skip the very first sample (energy baseline warm-up), use the rest for averages
        valid = self.results[1:] if len(self.results) > 1 else self.results

        avg_cpu  = sum(r["cpu_watts"]         for r in valid) / len(valid) if valid else 0.0
        avg_gpu  = sum(r["gpu_watts"]         for r in valid) / len(valid) if valid else 0.0
        avg_comp = sum(r["competitive_watts"] for r in valid) / len(valid) if valid else 0.0
        total_sig = avg_cpu + avg_gpu + avg_comp

        summary = {
            "benchmark_name":              self.benchmark_name,
            "cores":                       self.cores,
            "target":                      self.target,
            "hardware":                    self.hardware_info,
            "duration_seconds":            round(duration, 3),
            "sample_count":                len(self.results),
            "pure_target_watts":           avg_cpu if self.target == "cpu" else avg_gpu,
            "competitive_idle_watts":      avg_comp,
            "total_system_signature_watts":total_sig,
            "average_cpu_temp":            sum(r["cpu_temp"] for r in valid) / len(valid) if valid else 0.0,
            "average_gpu_temp":            sum(r["gpu_temp"] for r in valid) / len(valid) if valid else 0.0,
            "peak_ram_mb":                 self.peak_ram_mb,
            "samples":                     self.results,  # ALL samples, nothing dropped
        }

        results_dir = os.path.join(os.path.dirname(__file__), "results")
        os.makedirs(results_dir, exist_ok=True)
        cpu_name = self.hardware_info["cpu"]
        gpu_name = self.hardware_info["gpu"]
        safe_cpu = "".join(c if c.isalnum() else "_" for c in cpu_name)
        safe_gpu = "".join(c if c.isalnum() else "_" for c in gpu_name)
        hw_folder = f"{safe_cpu}__{safe_gpu}" if "Unknown" not in gpu_name else safe_cpu

        if self.target == "cpu":
            target_dir = os.path.join(results_dir, "raw", hw_folder, self.target, f"cores_{self.cores}")
        else:
            target_dir = os.path.join(results_dir, "raw", hw_folder, self.target)

        os.makedirs(target_dir, exist_ok=True)

        out_path = os.path.join(target_dir, f"{self.benchmark_name}_results.json")
        with open(out_path, "w") as f:
            json.dump(summary, f, indent=4)

        print(f"\n[Monitor] '{self.benchmark_name}' finished.")
        print(f"[Monitor] Samples recorded : {summary['sample_count']}")
        print(f"[Monitor] Duration         : {duration:.2f}s")
        print(f"[Monitor] Pure {self.target.upper()} Power  : {summary['pure_target_watts']:.2f}W")
        print(f"[Monitor] Total Sys Sig    : {total_sig:.2f}W")
        print(f"[Monitor] Results saved to : {out_path}")
        return summary
