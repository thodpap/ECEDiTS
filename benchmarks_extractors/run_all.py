#!/usr/bin/env python3
import os
import subprocess
import sys
import time
import csv
import glob
import json
import multiprocessing

# Ensure this script runs with Python 3
if sys.version_info[0] < 3:
    print("This script requires Python 3")
    sys.exit(1)

def fix_hardware_permissions(base_dir):
    """Checks for RAPL permissions and runs the fixer with sudo if needed."""
    # Common RAPL paths
    rapl_paths = [
        "/sys/class/powercap/intel-rapl:0/energy_uj",
        "/sys/devices/virtual/powercap/intel-rapl/intel-rapl:0/energy_uj",
        "/sys/class/powercap/amd-rapl:0/energy_uj"
    ]
    
    needs_fix = False
    found_any = False
    for p in rapl_paths:
        if os.path.exists(p):
            found_any = True
            if not os.access(p, os.R_OK):
                needs_fix = True
                break
    
    if found_any and needs_fix:
        # Avoid showing scary warnings; print a normal telemetry status note.
        # Only run sudo if running in an interactive terminal (isatty) and not non-interactive.
        if sys.stdin.isatty() and os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
            fixer_script = os.path.join(base_dir, "..", "fix_permissions.sh")
            if os.path.exists(fixer_script):
                print("🚀 Running telemetry permission fixer with sudo...")
                try:
                    subprocess.check_call(["sudo", "bash", fixer_script])
                    print("✅ Permissions fixed.")
                    return
                except Exception:
                    pass
        print("ℹ️ Hardware telemetry permissions missing. Using fallback telemetry estimation.")
    elif not found_any:
        print("ℹ️ Standard RAPL energy counters not found. Using fallback telemetry estimation.")
    else:
        print("✅ Hardware telemetry permissions are OK.")

def install_dependencies(base_dir):
    """Ensures dependencies from requirements.txt are installed."""
    # Skip pip check if all dependencies are already imported successfully
    try:
        import numpy
        import torch
        import psutil
        return
    except ImportError:
        pass

    req_file = os.path.join(base_dir, "requirements.txt")
    if not os.path.exists(req_file):
        return

    print("📦 Installing missing dependencies...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "-r", req_file])
    except Exception:
        pass

def consolidate_results(base_dir):
    raw_dir = os.path.join(base_dir, "results", "raw")
    output_file = os.path.join(base_dir, "results", "all_benchmarks.csv")
    
    if not os.path.exists(raw_dir):
        print(f"No raw results found in {raw_dir}")
        return

    json_files = glob.glob(os.path.join(raw_dir, "**", "*.json"), recursive=True)
    if not json_files:
        print("No JSON files to consolidate.")
        return

    print(f"Found {len(json_files)} individual benchmark runs. Consolidating...")

    all_headers = [
        "benchmark_name",
        "cores",
        "cpu_model",
        "gpu_model",
        "time_taken_s",
        "average_watts",
        "average_cpu_temp",
        "average_gpu_temp",
        "peak_ram_mb",
        "watts_history",
        "cpu_temp_history",
        "gpu_temp_history",
        "average_raw_cpu_watts",
        "average_raw_gpu_watts",
        "average_system_watts",
        "raw_cpu_history",
        "raw_gpu_history",
        "system_watts_history"
    ]

    rows_to_write = []
    for file_path in json_files:
        try:
            with open(file_path, 'r') as f:
                data = json.load(f)
                
            target = data.get("target", "cpu")
            samples = data.get("samples", [])
            average_watts = data.get("pure_target_watts", 0.0)
            
            if target == "cpu":
                watts_history = ";".join(f"{s.get('cpu_watts', 0.0):.2f}" for s in samples)
            else:
                watts_history = ";".join(f"{s.get('gpu_watts', 0.0):.2f}" for s in samples)
                
            cpu_temp_history = ";".join(f"{s.get('cpu_temp', 0.0):.1f}" for s in samples)
            gpu_temp_history = ";".join(f"{s.get('gpu_temp', 0.0):.1f}" for s in samples)
            
            raw_cpu_history = ";".join(f"{s.get('cpu_watts', 0.0):.2f}" for s in samples)
            raw_gpu_history = ";".join(f"{s.get('gpu_watts', 0.0):.2f}" for s in samples)
            system_watts_history = ";".join(f"{s.get('system_watts', 0.0):.2f}" for s in samples)
            
            avg_raw_cpu = 0.0
            avg_raw_gpu = 0.0
            avg_system = 0.0
            if samples:
                avg_raw_cpu = sum(s.get('cpu_watts', 0.0) for s in samples) / len(samples)
                avg_raw_gpu = sum(s.get('gpu_watts', 0.0) for s in samples) / len(samples)
                avg_system = sum(s.get('system_watts', 0.0) for s in samples) / len(samples)
                
            row = {
                "benchmark_name": data.get("benchmark_name"),
                "cores": data.get("cores", 1),
                "cpu_model": data.get("hardware", {}).get("cpu", "Unknown CPU"),
                "gpu_model": data.get("hardware", {}).get("gpu", "Unknown GPU"),
                "time_taken_s": f"{data.get('duration_seconds', 0.0):.2f}",
                "average_watts": f"{average_watts:.2f}",
                "average_cpu_temp": f"{data.get('average_cpu_temp', 0.0):.2f}",
                "average_gpu_temp": f"{data.get('average_gpu_temp', 0.0):.2f}",
                "peak_ram_mb": f"{data.get('peak_ram_mb', 0.0):.2f}",
                "watts_history": watts_history,
                "cpu_temp_history": cpu_temp_history,
                "gpu_temp_history": gpu_temp_history,
                "average_raw_cpu_watts": f"{avg_raw_cpu:.2f}",
                "average_raw_gpu_watts": f"{avg_raw_gpu:.2f}",
                "average_system_watts": f"{avg_system:.2f}",
                "raw_cpu_history": raw_cpu_history,
                "raw_gpu_history": raw_gpu_history,
                "system_watts_history": system_watts_history
            }
            rows_to_write.append(row)
        except Exception as e:
            print(f"Error parsing {file_path}: {e}")

    if not rows_to_write:
        print("No valid rows parsed from JSON files.")
        return

    # Write consolidated file
    with open(output_file, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=all_headers)
        writer.writeheader()
        for row in rows_to_write:
            writer.writerow(row)

    print(f"✅ Successfully consolidated into: {output_file}")
    print(f"Total records: {len(rows_to_write)}")

benchmark_names = {
    "cpu/matrix_mul.py": "cpu_matrix_mul",
    "cpu/memory_stress.py": "cpu_memory_stress",
    "cpu/prime_search.py": "cpu_prime_search",
    "cpu/compression_stress.py": "cpu_compression",
    "cpu/recursion_stress.py": "cpu_recursion",
    "gpu/gpu_matrix_mul.py": "gpu_matrix_mul",
    "gpu/gpu_memory_stress.py": "gpu_memory_stress",
    "gpu/gpu_fft_stress.py": "gpu_fft_stress"
}

def check_recorded(benchmark_script, cores, base_dir):
    from monitor import PowerMonitor
    benchmark_name = benchmark_names.get(benchmark_script)
    if not benchmark_name:
        return False
    
    # Temporarily set env var so monitor picks up core count
    old_val = os.environ.get("BENCHMARK_CORES")
    os.environ["BENCHMARK_CORES"] = str(cores)
    try:
        monitor = PowerMonitor(benchmark_name)
    finally:
        if old_val is not None:
            os.environ["BENCHMARK_CORES"] = old_val
        else:
            del os.environ["BENCHMARK_CORES"]
            
    results_dir = os.path.join(base_dir, "results")
    cpu_name = monitor.hardware_info["cpu"]
    gpu_name = monitor.hardware_info["gpu"]
    safe_cpu = "".join(c if c.isalnum() else "_" for c in cpu_name)
    safe_gpu = "".join(c if c.isalnum() else "_" for c in gpu_name)
    hw_folder = f"{safe_cpu}__{safe_gpu}" if "Unknown" not in gpu_name else safe_cpu

    if monitor.target == "cpu":
        target_dir = os.path.join(results_dir, "raw", hw_folder, monitor.target, f"cores_{cores}")
    else:
        target_dir = os.path.join(results_dir, "raw", hw_folder, monitor.target)
        
    out_path = os.path.join(target_dir, f"{benchmark_name}_results.json")
    return os.path.exists(out_path)

def run_all_benchmarks():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    # 1. Hardware Permissions (sudo if needed)
    fix_hardware_permissions(base_dir)

    # 2. Automatic Dependency Check
    install_dependencies(base_dir)

    cpu_benchmarks = [
        "cpu/matrix_mul.py",
        "cpu/memory_stress.py",
        "cpu/prime_search.py",
        "cpu/compression_stress.py",
        "cpu/recursion_stress.py"
    ]
    
    gpu_benchmarks = [
        "gpu/gpu_matrix_mul.py",
        "gpu/gpu_memory_stress.py",
        "gpu/gpu_fft_stress.py"
    ]
    
    try:
        max_cores = len(os.sched_getaffinity(0))
    except AttributeError:
        max_cores = multiprocessing.cpu_count()
        
    # Force every benchmark to utilize the maximum cores of the system
    cores_list = [max_cores]
        
    # Set environment variable to skip input prompts
    env = os.environ.copy()
    env["BENCHMARK_NON_INTERACTIVE"] = "1"
    
    print("=== Starting ECEDiTS Full Benchmark Suite ===")
    print(f"Max detected cores: {max_cores}")
    print(f"Cores configurations to run: {cores_list}")
    print("Mode: Fixed Workload (calibrated heavy workloads, ~120s on standard 24-core CPU)")
    
    # Total tasks to execute: CPU benchmarks * len(cores_list) + GPU benchmarks
    total_runs = len(cpu_benchmarks) * len(cores_list) + len(gpu_benchmarks)
    run_idx = 1
    
    # Run CPU benchmarks for each core count
    for core_count in cores_list:
        print(f"\n--- Running CPU Benchmarks with {core_count} Core(s) ---")
        for benchmark in cpu_benchmarks:
            script_path = os.path.join(base_dir, benchmark)
            if not os.path.exists(script_path):
                print(f"Skipping {benchmark}: File not found at {script_path}")
                continue
                
            if check_recorded(benchmark, core_count, base_dir):
                print(f"[{run_idx}/{total_runs}] Skipping {benchmark} (already recorded).")
                run_idx += 1
                continue
                
            print(f"[{run_idx}/{total_runs}] Running {benchmark} on {core_count} core(s)...")
            current_env = env.copy()
            current_env["CUDA_VISIBLE_DEVICES"] = ""
            current_env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
            current_env["BENCHMARK_CORES"] = str(core_count)
            
            try:
                subprocess.run([sys.executable, script_path], env=current_env, check=True)
            except subprocess.CalledProcessError as e:
                print(f"Error running {benchmark} with {core_count} core(s): {e}")
            except KeyboardInterrupt:
                print("\nSuite interrupted by user.")
                return
            finally:
                run_idx += 1

    # Run GPU benchmarks (once each, as core configuration is GPU-internal)
    print(f"\n--- Running GPU Benchmarks ---")
    for benchmark in gpu_benchmarks:
        script_path = os.path.join(base_dir, benchmark)
        if not os.path.exists(script_path):
            print(f"Skipping {benchmark}: File not found at {script_path}")
            continue
            
        if check_recorded(benchmark, max_cores, base_dir):
            print(f"[{run_idx}/{total_runs}] Skipping {benchmark} (already recorded).")
            run_idx += 1
            continue
            
        print(f"[{run_idx}/{total_runs}] Running {benchmark}...")
        current_env = env.copy()
        if "CUDA_VISIBLE_DEVICES" in current_env:
            del current_env["CUDA_VISIBLE_DEVICES"]
        # Set cores to max_cores to reflect system configuration
        current_env["BENCHMARK_CORES"] = str(max_cores)
        
        try:
            subprocess.run([sys.executable, script_path], env=current_env, check=True)
        except subprocess.CalledProcessError as e:
            # Check if this is a CUDA compatibility error
            if "CUDA error: no kernel image is available for execution on the device" in str(e):
                print(f"⚠️  GPU compatibility issue with {benchmark}. This is likely due to PyTorch/CUDA version mismatch.")
                print("💡 Try installing a PyTorch version compatible with your GPU architecture.")
            else:
                print(f"Error running {benchmark}: {e}")
        except KeyboardInterrupt:
            print("\nSuite interrupted by user.")
            return
        finally:
            run_idx += 1
            
    print("\n=== All Benchmarks Completed ===")
    
    # Consolidate results automatically
    try:
        consolidate_results(base_dir)
    except Exception as e:
        print(f"Note: Could not consolidate results: {e}")
        
    print(f"Consolidated results can be found in: {os.path.join(base_dir, 'results', 'all_benchmarks.csv')}")

def ensure_venv_and_respawn():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    venv_dir = os.path.join(base_dir, ".venv")
    
    if sys.platform == "win32":
        venv_python = os.path.join(venv_dir, "Scripts", "python.exe")
    else:
        venv_python = os.path.join(venv_dir, "bin", "python3")
        
    current_python_real = os.path.realpath(sys.executable)
    venv_python_real = os.path.realpath(venv_python)
    
    if current_python_real == venv_python_real:
        return

    # Check if venv exists and has dependencies satisfied
    venv_ok = False
    if os.path.exists(venv_python):
        try:
            subprocess.check_call([venv_python, "-c", "import numpy, torch, psutil"], 
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            venv_ok = True
        except Exception:
            pass

    if not venv_ok:
        print("🔄 Setting up local virtual environment (.venv) to ensure correct dependency versions...")
        if not os.path.exists(venv_dir):
            print("📁 Creating virtual environment...")
            try:
                subprocess.check_call([sys.executable, "-m", "venv", venv_dir])
            except Exception as e:
                print(f"❌ Failed to create virtual environment: {e}")
                return
                
        req_file = os.path.join(base_dir, "requirements.txt")
        if os.path.exists(req_file):
            print("📦 Installing/updating dependencies inside .venv...")
            try:
                subprocess.check_call([venv_python, "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
                subprocess.check_call([venv_python, "-m", "pip", "install", "--quiet", "-r", req_file])
            except Exception as e:
                print(f"⚠️ Warning: Failed to install/upgrade dependencies: {e}")
            
    print("🚀 Respawning benchmark suite inside .venv...")
    args = [venv_python] + sys.argv
    try:
        os.execv(venv_python, args)
    except Exception as e:
        print(f"❌ Failed to respawn process: {e}")
        sys.exit(1)

if __name__ == "__main__":
    ensure_venv_and_respawn()
    run_all_benchmarks()
