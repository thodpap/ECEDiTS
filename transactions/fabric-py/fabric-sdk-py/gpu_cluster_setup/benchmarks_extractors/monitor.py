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
        
    def _find_cpu_energy_sources(self):
        """Finds all distinct RAPL energy sources (Package, DRAM, etc.) without double-counting."""
        import glob
        sources = []
        
        # RAPL paths
        rapl_base = "/sys/class/powercap/intel-rapl:*"
        # Top level domains are intel-rapl:0, intel-rapl:1, etc.
        for domain_path in glob.glob(rapl_base):
            # Check if this domain has an energy file
            energy_file = os.path.join(domain_path, "energy_uj")
            if os.path.exists(energy_file):
                # Get domain name
                with open(os.path.join(domain_path, "name"), "r") as f:
                    name = f.read().strip()
                
                # We want to capture 'package' (which includes cores/uncore) 
                # and 'dram' (which is often separate or a sibling).
                # To avoid double counting, we only take top-level intel-rapl:N domains.
                # However, on some systems, DRAM is a sub-domain.
                sources.append({"path": energy_file, "name": name, "last_energy": None})
                
                # Also check for DRAM sub-domains if they are not included in package
                # (This varies by BIOS/Kernel, but summing sub-domains usually leads to double counting)
                # For high-fidelity, we stick to top-level domains.
        
        # AMD Energy via hwmon
        for d in glob.glob("/sys/class/hwmon/hwmon*/name"):
            try:
                with open(d, "r") as f:
                    if f.read().strip() == "amd_energy":
                        hwmon_dir = os.path.dirname(d)
                        for energy_file in glob.glob(os.path.join(hwmon_dir, "energy*_input")):
                            # Try to get label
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
                # Handle multi-GPU names
                info["gpu"] = nvidia_info.split('\n')[0]
        except Exception:
            # Apple Silicon GPU or other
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
        
        # 1. Update CPU Energy
        total_cpu_joules = 0.0
        current_time = time.time()
        
        for src in self.cpu_energy_sources:
            try:
                with open(src["path"], "r") as f:
                    curr = float(f.read())
                
                if src["last_energy"] is not None:
                    delta_uj = curr - src["last_energy"]
                    # Handle RAPL counter rollover
                    if delta_uj < 0: delta_uj = 0
                    
                    # Convert to Joules
                    joules = delta_uj / 1000000.0
                    # If it's the 1-second interval, Watts = Joules / time_delta
                    dt = current_time - (self._last_poll_time if hasattr(self, "_last_poll_time") else self.start_time)
                    if dt > 0:
                        total_cpu_joules += joules / dt
                
                src["last_energy"] = curr
            except Exception:
                pass
        
        data["cpu_watts"] = total_cpu_joules
        self._last_poll_time = current_time
        
        # 2. Update GPU Power (Total Board Power)
        try:
            gpu_pwr = subprocess.check_output(["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"]).decode().strip()
            # Sum up if multiple GPUs, but usually we isolate one
            data["gpu_watts"] = sum(float(p) for p in gpu_pwr.split('\n'))
        except Exception:
            pass
            
        return data

    def _monitor_loop(self):
        process = psutil.Process(os.getpid())
        # Initial poll to prime counters
        if self.os_type == "Linux":
            self._get_power_linux()
        
        while self.running:
            current_time = time.time()
            sample = {
                "timestamp": current_time - self.start_time, 
                "cpu_watts": 0.0, 
                "gpu_watts": 0.0,
                "competitive_watts": 0.0, # Idle power of the non-target component
                "system_watts": 0.0,
                "cpu_temp": self._get_cpu_temp(),
                "gpu_temp": self._get_gpu_temp()
            }
            
            # Track Process Memory in MB
            current_ram_mb = 0.0
            try:
                current_ram_mb = process.memory_info().rss / (1024 * 1024)
                if current_ram_mb > self.peak_ram_mb:
                    self.peak_ram_mb = current_ram_mb
            except Exception:
                pass

            if self.os_type == "Linux":
                pwr = self._get_power_linux()
                
                sample.update({
                    "ram_mb": current_ram_mb,
                    "cpu_watts": pwr["cpu_watts"] if self.target in ["cpu", "all"] else 0.0,
                    "gpu_watts": pwr["gpu_watts"] if self.target in ["gpu", "all"] else 0.0,
                    "competitive_watts": pwr["gpu_watts"] if self.target == "cpu" else pwr["cpu_watts"] if self.target == "gpu" else 0.0
                })
                
                # System Power (Battery discharge if laptop)
                sample["system_watts"] = self._get_system_power_linux()
                    
            elif self.os_type == "Darwin":
                pwr = self._get_power_macos()
                if self.target == "cpu":
                    sample["cpu_watts"] = pwr["cpu_watts"]
                    sample["competitive_watts"] = pwr["gpu_watts"]
                elif self.target == "gpu":
                    sample["gpu_watts"] = pwr["gpu_watts"]
                    sample["competitive_watts"] = pwr["cpu_watts"]
                else:
                    sample["cpu_watts"] = pwr["cpu_watts"]
                    sample["gpu_watts"] = pwr["gpu_watts"]
                sample["system_watts"] = pwr["system_watts"]
            
            self.results.append(sample)
            time.sleep(self.interval)

    def stop(self):
        self.running = False
        self.end_time = time.time()
        self.thread.join()
        duration = self.end_time - self.start_time
        
        # Valid samples (exclude first one if it's zero from priming)
        valid_results = self.results[1:] if len(self.results) > 1 else self.results
        
        avg_cpu = sum(r["cpu_watts"] for r in valid_results) / len(valid_results) if valid_results else 0
        avg_gpu = sum(r["gpu_watts"] for r in valid_results) / len(valid_results) if valid_results else 0
        avg_comp = sum(r["competitive_watts"] for r in valid_results) / len(valid_results) if valid_results else 0
        avg_cpu_temp = sum(r.get("cpu_temp", 0) for r in valid_results) / len(valid_results) if valid_results else 0
        avg_gpu_temp = sum(r.get("gpu_temp", 0) for r in valid_results) / len(valid_results) if valid_results else 0
        avg_system = sum(r.get("system_watts", 0) for r in valid_results) / len(valid_results) if valid_results else 0

        # The "Full System Signature" for this workload
        # Pure Target + Competitive Idle
        total_sig_watts = avg_cpu + avg_gpu + avg_comp

        summary = {
            "benchmark_name": self.benchmark_name,
            "target": self.target,
            "hardware": self.hardware_info,
            "duration_seconds": duration,
            "pure_target_watts": avg_cpu if self.target == "cpu" else avg_gpu,
            "competitive_idle_watts": avg_comp,
            "total_system_signature_watts": total_sig_watts,
            "average_cpu_temp": avg_cpu_temp,
            "average_gpu_temp": avg_gpu_temp,
            "peak_ram_mb": self.peak_ram_mb,
            "samples": self.results
        }
        
        # Legacy compatibility and file saving
        results_dir = os.path.join(os.path.dirname(__file__), "results")
        os.makedirs(results_dir, exist_ok=True)
        
        cpu_name = self.hardware_info.get("cpu", "UnknownCPU")
        gpu_name = self.hardware_info.get("gpu", "UnknownGPU")
        safe_cpu = "".join([c if c.isalnum() else "_" for c in cpu_name])
        safe_gpu = "".join([c if c.isalnum() else "_" for c in gpu_name])
        hardware_folder = f"{safe_cpu}__{safe_gpu}" if "Unknown" not in gpu_name else safe_cpu
        
        target_subfolder = self.target
        hardware_dir = os.path.join(results_dir, "raw", hardware_folder, target_subfolder)
        os.makedirs(hardware_dir, exist_ok=True)

        output_path = os.path.join(hardware_dir, f"{self.benchmark_name}_results.json")
        with open(output_path, "w") as f:
            json.dump(summary, f, indent=4)
            
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_path = os.path.join(hardware_dir, f"{self.benchmark_name}_{timestamp_str}.csv")
        
        import csv
        with open(csv_path, mode='w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow([
                "benchmark_name", "cpu_model", "gpu_model", "time_taken_s", 
                "average_watts", "average_cpu_temp", "average_gpu_temp", "peak_ram_mb", 
                "pure_target_watts", "competitive_idle_watts", "total_signature_watts"
            ])
            writer.writerow([
                self.benchmark_name,
                self.hardware_info["cpu"],
                self.hardware_info["gpu"],
                f"{duration:.2f}",
                f"{total_sig_watts:.2f}", # Store total signature as average_watts for legacy
                f"{avg_cpu_temp:.2f}",
                f"{avg_gpu_temp:.2f}",
                f"{self.peak_ram_mb:.2f}",
                f"{summary['pure_target_watts']:.2f}",
                f"{avg_comp:.2f}",
                f"{total_sig_watts:.2f}"
            ])

        print(f"\n[Monitor] Benchmark '{self.benchmark_name}' finished.")
        print(f"[Monitor] Pure {self.target.upper()} Power: {summary['pure_target_watts']:.2f}W")
        print(f"[Monitor] Competitive Idle ({'GPU' if self.target=='cpu' else 'CPU'}): {avg_comp:.2f}W")
        print(f"[Monitor] Total System Signature: {total_sig_watts:.2f}W")
        print(f"[Monitor] Peak RAM Used: {self.peak_ram_mb:.2f} MB")
        
        return summary

    def _get_system_power_linux(self):
        """Attempts to read total system power via battery discharge rate (laptop only)."""
        try:
            import glob
            for battery in glob.glob("/sys/class/power_supply/BAT*"):
                status_path = os.path.join(battery, "status")
                if os.path.exists(status_path):
                    with open(status_path, "r") as f:
                        if f.read().strip() != "Discharging":
                            continue
                
                # Try power_now (microwatts)
                power_path = os.path.join(battery, "power_now")
                if os.path.exists(power_path):
                    with open(power_path, "r") as f:
                        return float(f.read()) / 1000000.0
                
                # Fallback to voltage_now * current_now
                voltage_path = os.path.join(battery, "voltage_now")
                current_path = os.path.join(battery, "current_now")
                if os.path.exists(voltage_path) and os.path.exists(current_path):
                    with open(voltage_path, "r") as fv, open(current_path, "r") as fc:
                        v = float(fv.read())
                        c = float(fc.read())
                        return (v * c) / 1e12 # microvolts * microamps -> watts
        except Exception:
            pass
        return 0.0

    def _get_power_macos(self):
        # powermetrics requires sudo.
        try:
            cmd = ["sudo", "powermetrics", "-i", "1000", "-n", "1", "--samplers", "cpu_power,gpu_power"]
            output = subprocess.check_output(cmd).decode()
            
            res = {"cpu_watts": 0.0, "gpu_watts": 0.0, "system_watts": 0.0}
            for line in output.split("\n"):
                if "CPU Power:" in line:
                    res["cpu_watts"] = float(line.split(":")[1].strip().replace("mW", "")) / 1000.0
                if "GPU Power:" in line:
                    res["gpu_watts"] = float(line.split(":")[1].strip().replace("mW", "")) / 1000.0
                if "Combined Power (CPU+GPU+Others):" in line:
                    res["system_watts"] = float(line.split(":")[1].strip().replace("mW", "")) / 1000.0
            return res
        except Exception:
            return {"cpu_watts": 0.0, "gpu_watts": 0.0, "system_watts": 0.0}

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
            current_time = time.time()
            sample = {
                "timestamp": current_time - self.start_time, 
                "cpu_watts": 0.0, 
                "gpu_watts": 0.0,
                "raw_cpu_watts": 0.0,
                "raw_gpu_watts": 0.0,
                "system_watts": 0.0,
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
                if self.cpu_power_path:
                    try:
                        with open(self.cpu_power_path, "r") as f:
                            current_energy = int(f.read())
                        if last_rapl_energy is not None:
                            # Watts = Joules / Seconds
                            joules = (current_energy - last_rapl_energy) / 1000000.0
                            seconds = current_time - last_rapl_time
                            if seconds > 0:
                                val = joules / seconds
                                sample["raw_cpu_watts"] = val
                                # Apply legacy filtering logic
                                if self.target == "cpu" or self.target == "all":
                                    sample["cpu_watts"] = val
                        last_rapl_energy = current_energy
                        last_rapl_time = current_time
                    except Exception as e:
                        if not hasattr(self, "_cpu_warned"):
                            print(f"[Monitor] Warning: Could not read CPU power ({e}).")
                            self._cpu_warned = True
                
                # NVIDIA GPU
                try:
                    gpu_pwr = subprocess.check_output(["nvidia-smi", "--query-gpu=power.draw", "--format=csv,noheader,nounits"]).decode().strip()
                    val = float(gpu_pwr)
                    sample["raw_gpu_watts"] = val
                    if self.target == "gpu" or self.target == "all":
                        sample["gpu_watts"] = val
                except Exception:
                    pass
                
                # System Power (Battery)
                sample["system_watts"] = self._get_system_power_linux()
                    
            elif self.os_type == "Darwin":
                pwr = self._get_power_macos()
                sample["raw_cpu_watts"] = pwr["cpu_watts"]
                sample["raw_gpu_watts"] = pwr["gpu_watts"]
                sample["system_watts"] = pwr["system_watts"]
                
                # Apply legacy filtering
                if self.target == "cpu" or self.target == "all":
                    sample["cpu_watts"] = pwr["cpu_watts"]
                if self.target == "gpu" or self.target == "all":
                    sample["gpu_watts"] = pwr["gpu_watts"]
            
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
        
        # New Metrics
        avg_raw_cpu = sum(r.get("raw_cpu_watts", 0) for r in self.results) / len(self.results) if self.results else 0
        avg_raw_gpu = sum(r.get("raw_gpu_watts", 0) for r in self.results) / len(self.results) if self.results else 0
        avg_system = sum(r.get("system_watts", 0) for r in self.results) / len(self.results) if self.results else 0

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
            "average_raw_cpu_watts": avg_raw_cpu,
            "average_raw_gpu_watts": avg_raw_gpu,
            "average_system_watts": avg_system,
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

        # Determine subfolder based on target (cpu/gpu/all)
        target_subfolder = "cpu" if self.target == "cpu" else "gpu" if self.target == "gpu" else "other"
        hardware_dir = os.path.join(results_dir, "raw", hardware_folder, target_subfolder)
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
            # Write header with new columns at the end to preserve compatibility
            writer.writerow([
                "benchmark_name", "cpu_model", "gpu_model", "time_taken_s", 
                "average_watts", "average_cpu_temp", "average_gpu_temp", "peak_ram_mb", 
                "watts_history", "cpu_temp_history", "gpu_temp_history",
                "average_raw_cpu_watts", "average_raw_gpu_watts", "average_system_watts",
                "raw_cpu_history", "raw_gpu_history", "system_watts_history"
            ])
            
            # Legacy watts_history (filtered)
            watts_history = [round(r["cpu_watts"] + r["gpu_watts"], 2) for r in self.results]
            history_str = ";".join(map(str, watts_history))
            
            cpu_temp_history = [round(r.get("cpu_temp", 0), 2) for r in self.results]
            cpu_temp_str = ";".join(map(str, cpu_temp_history))
            
            gpu_temp_history = [round(r.get("gpu_temp", 0), 2) for r in self.results]
            gpu_temp_str = ";".join(map(str, gpu_temp_history))
            
            # New Raw Histories
            raw_cpu_hist = ";".join(map(str, [round(r.get("raw_cpu_watts", 0), 2) for r in self.results]))
            raw_gpu_hist = ";".join(map(str, [round(r.get("raw_gpu_watts", 0), 2) for r in self.results]))
            system_hist = ";".join(map(str, [round(r.get("system_watts", 0), 2) for r in self.results]))
            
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
                gpu_temp_str,
                # New Fields
                f"{avg_raw_cpu:.2f}",
                f"{avg_raw_gpu:.2f}",
                f"{avg_system:.2f}",
                raw_cpu_hist,
                raw_gpu_hist,
                system_hist
            ])

        print(f"\n[Monitor] Benchmark '{self.benchmark_name}' finished.")
        print(f"[Monitor] Total Time: {duration:.2f}s")
        print(f"[Monitor] Avg CPU Power: {avg_cpu:.2f}W (Filtered) | Raw: {avg_raw_cpu:.2f}W")
        print(f"[Monitor] Avg GPU Power: {avg_gpu:.2f}W (Filtered) | Raw: {avg_raw_gpu:.2f}W")
        if avg_system > 0:
            print(f"[Monitor] Avg System Power (Battery): {avg_system:.2f}W")
        print(f"[Monitor] Peak RAM Used: {self.peak_ram_mb:.2f} MB")
        print(f"[Monitor] Results saved to: {output_path} and {csv_path}")
        return summary
