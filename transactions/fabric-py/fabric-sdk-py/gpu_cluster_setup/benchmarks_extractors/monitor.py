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
    def __init__(self, benchmark_name, interval=5):
        self.os_type = platform.system()
        self.benchmark_name = benchmark_name
        # Determine target component from name
        self.target = "cpu" if "cpu" in benchmark_name.lower() else "gpu" if "gpu" in benchmark_name.lower() else "all"
        self.interval = interval
        self.results = []
        self.running = False
        self.start_time = None
        self.end_time = None
        self.hardware_info = self._get_hardware_info()
        self.peak_ram_mb = 0.0
        self.cpu_energy_sources = self._find_cpu_energy_sources()
        self.stop_event = threading.Event()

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
        package_sources = []
        other_sources = []
        rapl_base = "/sys/class/powercap/intel-rapl:*"
        for domain_path in glob.glob(rapl_base):
            energy_file = os.path.join(domain_path, "energy_uj")
            if os.path.exists(energy_file) and os.access(energy_file, os.R_OK):
                try:
                    with open(os.path.join(domain_path, "name"), "r") as f:
                        name = f.read().strip()
                    source_info = {"path": energy_file, "name": name, "last_energy": None}
                    # Check if it's a top-level package domain (exactly 1 colon in directory name)
                    # or if the name contains 'package'
                    if "package" in name.lower() or os.path.basename(domain_path).count(':') == 1:
                        package_sources.append(source_info)
                    else:
                        other_sources.append(source_info)
                except Exception:
                    pass

        # If we found package-level sources, use them to avoid double-counting cores/dram/etc.
        if package_sources:
            sources.extend(package_sources)
        elif other_sources:
            sources.extend(other_sources)

        # AMD Energy via hwmon (only if no RAPL sources are found)
        if not sources:
            amd_package_sources = []
            amd_other_sources = []
            for d in glob.glob("/sys/class/hwmon/hwmon*/name"):
                try:
                    with open(d, "r") as f:
                        if f.read().strip() == "amd_energy":
                            hwmon_dir = os.path.dirname(d)
                            for energy_file in glob.glob(os.path.join(hwmon_dir, "energy*_input")):
                                if os.path.exists(energy_file) and os.access(energy_file, os.R_OK):
                                    label_file = energy_file.replace("input", "label")
                                    label = "AMD Energy"
                                    if os.path.exists(label_file):
                                        with open(label_file, "r") as fl:
                                            label = fl.read().strip()
                                    source_info = {"path": energy_file, "name": label, "last_energy": None}
                                    if "pkg" in label.lower() or "package" in label.lower():
                                        amd_package_sources.append(source_info)
                                    else:
                                        amd_other_sources.append(source_info)
                except Exception:
                    pass

            if amd_package_sources:
                sources.extend(amd_package_sources)
            elif amd_other_sources:
                sources.extend(amd_other_sources)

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
                info["cpu"] = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], timeout=2).decode().strip()
            elif platform.system() == "Windows":
                try:
                    import winreg
                    key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
                    info["cpu"] = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
                except Exception:
                    info["cpu"] = platform.processor()
        except Exception:
            pass

        # GPU Info (NVIDIA)
        try:
            nvidia_info = subprocess.check_output(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], timeout=2).decode().strip()
            if nvidia_info:
                info["gpu"] = nvidia_info.split('\n')[0]
        except Exception:
            if platform.system() == "Darwin":
                try:
                    is_apple_silicon = subprocess.check_output(["sysctl", "-n", "hw.optional.arm64"], timeout=2).decode().strip() == "1"
                    if is_apple_silicon:
                        info["gpu"] = "Apple Integrated GPU"
                except Exception:
                    pass

        # GPU Info (AMD/Intel on Linux)
        if platform.system() == "Linux" and "Unknown" in info["gpu"]:
            try:
                import glob
                for d in glob.glob("/sys/class/hwmon/hwmon*/name"):
                    with open(d, "r") as f:
                        hwmon_name = f.read().strip()
                    if hwmon_name == "amdgpu":
                        info["gpu"] = "AMD Radeon GPU"
                        break
                    elif hwmon_name in ["i915", "xe"]:
                        info["gpu"] = "Intel Graphics GPU"
                        break
            except Exception:
                pass

        # GPU Info (Windows)
        if platform.system() == "Windows" and "Unknown" in info["gpu"]:
            try:
                out = subprocess.check_output(["wmic", "path", "win32_VideoController", "get", "name"], timeout=2, stderr=subprocess.DEVNULL)
                lines = [line.strip() for line in out.decode().split('\n') if line.strip() and "name" not in line.lower()]
                if lines:
                    info["gpu"] = lines[0]
            except Exception:
                pass

        return info

    def _get_cpu_power_linux(self):
        total_cpu_joules_per_sec = 0.0
        current_time = time.time()
        dt = current_time - (self._last_poll_time if hasattr(self, "_last_poll_time") else self.start_time)

        if dt < 0.1:
            self._last_poll_time = current_time
            return 0.0

        for src in self.cpu_energy_sources:
            try:
                with open(src["path"], "r") as f:
                    curr = float(f.read())

                if src["last_energy"] is not None:
                    delta_uj = curr - src["last_energy"]
                    if delta_uj < 0:
                        delta_uj = 0  # Rollover

                    joules = delta_uj / 1000000.0
                    total_cpu_joules_per_sec += joules / dt

                src["last_energy"] = curr
            except Exception:
                pass

        self._last_poll_time = current_time
        return total_cpu_joules_per_sec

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
            output = subprocess.check_output(cmd, timeout=5).decode()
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

    def _get_gpu_power(self):
        gpu_watts = 0.0
        # 1. Try Nvidia
        try:
            cmd = "nvidia-smi"
            if self.os_type == "Windows":
                import shutil
                if not shutil.which("nvidia-smi"):
                    standard_path = r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"
                    if os.path.exists(standard_path):
                        cmd = standard_path
            gpu_pwr = subprocess.check_output(
                [cmd, "--query-gpu=power.draw", "--format=csv,noheader,nounits"],
                timeout=2,
                stderr=subprocess.DEVNULL
            ).decode().strip()
            gpu_watts += sum(float(p) for p in gpu_pwr.split('\n'))
        except Exception:
            pass

        # 2. Try AMD/Intel GPU on Linux
        if self.os_type == "Linux":
            try:
                import glob
                for d in glob.glob("/sys/class/hwmon/hwmon*/name"):
                    with open(d, "r") as f:
                        name = f.read().strip()
                    if name in ["amdgpu", "i915", "xe"]:
                        hwmon_dir = os.path.dirname(d)
                        for power_fname in ["power1_average", "power1_input"]:
                            power_file = os.path.join(hwmon_dir, power_fname)
                            if os.path.exists(power_file):
                                with open(power_file, "r") as fp:
                                    gpu_watts += float(fp.read().strip()) / 1000000.0
                                    break
            except Exception:
                pass
        return gpu_watts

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
        # 1. Try Nvidia
        try:
            cmd = "nvidia-smi"
            if self.os_type == "Windows":
                import shutil
                if not shutil.which("nvidia-smi"):
                    standard_path = r"C:\Program Files\NVIDIA Corporation\NVSMI\nvidia-smi.exe"
                    if os.path.exists(standard_path):
                        cmd = standard_path
            temp = subprocess.check_output(
                [cmd, "--query-gpu=temperature.gpu", "--format=csv,noheader"],
                timeout=2,
                stderr=subprocess.DEVNULL
            ).decode().strip()
            if temp:
                return float(temp.split('\n')[0])
        except Exception:
            pass

        # 2. Try AMD/Intel GPU on Linux
        if self.os_type == "Linux":
            try:
                import glob
                for d in glob.glob("/sys/class/hwmon/hwmon*/name"):
                    with open(d, "r") as f:
                        name = f.read().strip()
                    if name in ["amdgpu", "i915", "xe"]:
                        hwmon_dir = os.path.dirname(d)
                        temp_file = os.path.join(hwmon_dir, "temp1_input")
                        if os.path.exists(temp_file):
                            with open(temp_file, "r") as ft:
                                return float(ft.read().strip()) / 1000.0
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
            self._get_cpu_power_linux()

        while self.running:
            # Sleep first, wake up on interval or when stopped
            interrupted = self.stop_event.wait(self.interval)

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
                    sample["cpu_watts"] = self._get_cpu_power_linux()
                    sample["gpu_watts"] = self._get_gpu_power()
                    sample["system_watts"] = self._get_system_power_linux()
                elif self.os_type == "Darwin":
                    pwr = self._get_power_macos()
                    sample["cpu_watts"] = pwr["cpu_watts"]
                    sample["gpu_watts"] = pwr["gpu_watts"] if pwr["gpu_watts"] > 0.0 else self._get_gpu_power()
                    sample["system_watts"] = pwr["system_watts"]
                elif self.os_type == "Windows":
                    sample["gpu_watts"] = self._get_gpu_power()
                    sample["system_watts"] = 0.0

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

            if interrupted:
                break

    def start(self):
        print(f"\n[Monitor] Starting power monitoring for '{self.benchmark_name}' (interval={self.interval}s)...")
        self.running = True
        self.stop_event.clear()
        self.start_time = time.time()
        self.thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        self.stop_event.set()
        self.thread.join()
        duration = time.time() - self.start_time

        # All samples are valid now as we wait first and sample at the end if interrupted
        valid = self.results

        avg_cpu  = sum(r["cpu_watts"]         for r in valid) / len(valid) if valid else 0.0
        avg_gpu  = sum(r["gpu_watts"]         for r in valid) / len(valid) if valid else 0.0
        avg_comp = sum(r["competitive_watts"] for r in valid) / len(valid) if valid else 0.0
        total_sig = avg_cpu + avg_gpu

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
