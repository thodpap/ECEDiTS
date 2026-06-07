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
        print("🔐 Hardware telemetry permissions missing (RAPL).")
        fixer_script = os.path.join(base_dir, "..", "fix_permissions.sh")
        if os.path.exists(fixer_script):
            # Only run sudo if running in an interactive terminal to avoid blocking
            if sys.stdin.isatty() and os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
                print(f"🚀 Running {fixer_script} with sudo...")
                try:
                    # Use sudo to run the script. This will prompt the user for a password.
                    subprocess.check_call(["sudo", "bash", fixer_script])
                    print("✅ Permissions fixed.")
                except Exception as e:
                    print(f"❌ Failed to fix permissions: {e}")
            else:
                print("⚠️ Non-interactive environment detected. Skipping automatic sudo fixer.")
                print(f"💡 Please run: sudo bash {fixer_script} manually to enable RAPL counters.")
        else:
            print(f"⚠️ Warning: Permission fixer not found at {fixer_script}")
    elif not found_any:
        print("ℹ️  No standard RAPL energy counters found. This might be a VM or unsupported hardware.")
    else:
        print("✅ Hardware telemetry permissions are OK.")

def install_dependencies(base_dir):
    """Ensures dependencies from requirements.txt are installed."""
    req_file = os.path.join(base_dir, "requirements.txt")
    if not os.path.exists(req_file):
        print(f"⚠️ Warning: {req_file} not found. Skipping auto-dependency installation.")
        return

    print("📦 Checking and installing dependencies...")
    try:
        # We use sys.executable to ensure we install to the correct environment
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "--upgrade", "pip"])
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", "-r", req_file])
        print("✅ Dependencies verified.")
    except Exception as e:
        print(f"❌ Error installing dependencies: {e}")
        print("Continuing anyway, but benchmarks might fail...")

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
        
    cores_list_env = os.environ.get("BENCHMARK_CORES_LIST")
    if cores_list_env:
        try:
            cores_list = [int(c.strip()) for c in cores_list_env.split(",") if c.strip().isdigit()]
        except ValueError:
            cores_list = [max_cores]
    else:
        cores_list = [max_cores]
        
    # Set environment variable to skip input prompts
    env = os.environ.copy()
    env["BENCHMARK_NON_INTERACTIVE"] = "1"
    
    print("=== Starting ECEDiTS Full Benchmark Suite ===")
    print(f"Max detected cores: {max_cores}")
    print(f"Cores configurations to run: {cores_list}")
    print(f"Mode: Task-based (fixed workload, measured time)")
    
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
            
        print(f"[{run_idx}/{total_runs}] Running {benchmark}...")
        current_env = env.copy()
        if "CUDA_VISIBLE_DEVICES" in current_env:
            del current_env["CUDA_VISIBLE_DEVICES"]
        # Set cores to 1 as default for GPU
        current_env["BENCHMARK_CORES"] = "1"
        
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

if __name__ == "__main__":
    run_all_benchmarks()
