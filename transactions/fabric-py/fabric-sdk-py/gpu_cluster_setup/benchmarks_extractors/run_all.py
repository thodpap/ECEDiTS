#!/usr/bin/env python3
import os
import subprocess
import sys
import time
import csv
import glob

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
            print(f"🚀 Running {fixer_script} with sudo...")
            try:
                # Use sudo to run the script. This will prompt the user for a password.
                subprocess.check_call(["sudo", "bash", fixer_script])
                print("✅ Permissions fixed.")
            except Exception as e:
                print(f"❌ Failed to fix permissions: {e}")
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

    csv_files = glob.glob(os.path.join(raw_dir, "**", "*.csv"), recursive=True)
    if not csv_files:
        print("No CSV files to consolidate.")
        return

    # Filter out the consolidated file itself if it was somehow in the glob
    csv_files = [f for f in csv_files if os.path.abspath(f) != os.path.abspath(output_file)]

    print(f"Found {len(csv_files)} individual benchmark runs. Consolidating...")

    # We use a set of all possible columns to handle mixed versions of CSVs
    all_headers = []
    data_by_file = {}

    for file_path in csv_files:
        try:
            with open(file_path, 'r', newline='') as f:
                reader = csv.DictReader(f)
                rows = list(reader)
                if rows:
                    data_by_file[file_path] = rows
                    # Collect all unique field names
                    for field in reader.fieldnames:
                        if field not in all_headers:
                            all_headers.append(field)
        except Exception as e:
            print(f"Error reading {file_path}: {e}")

    if not data_by_file:
        print("No valid data found in CSV files.")
        return

    # Write consolidated file using the union of all headers found
    with open(output_file, 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=all_headers)
        writer.writeheader()
        for file_path, rows in data_by_file.items():
            for row in rows:
                writer.writerow(row)

    print(f"✅ Successfully consolidated into: {output_file}")
    print(f"Total records: {len(data_by_file)}")

def run_all_benchmarks():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    # 1. Hardware Permissions (sudo if needed)
    fix_hardware_permissions(base_dir)

    # 2. Automatic Dependency Check
    install_dependencies(base_dir)

    # List of benchmark scripts relative to benchmarks_extractors directory
    benchmarks = [
        "cpu/matrix_mul.py",
        "cpu/memory_stress.py",
        "cpu/prime_search.py",
        "cpu/compression_stress.py",
        "cpu/recursion_stress.py",
        "gpu/gpu_matrix_mul.py",
        "gpu/gpu_memory_stress.py",
        "gpu/gpu_fft_stress.py"
    ]
    
    base_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Set environment variable to skip input prompts
    env = os.environ.copy()
    env["BENCHMARK_NON_INTERACTIVE"] = "1"
    
    print("=== Starting ECEDiTS Full Benchmark Suite ===")
    print(f"Total benchmarks to run: {len(benchmarks)}")
    
    for i, benchmark in enumerate(benchmarks):
        script_path = os.path.join(base_dir, benchmark)
        if not os.path.exists(script_path):
            print(f"Skipping {benchmark}: File not found at {script_path}")
            continue
            
        print(f"\n[{i+1}/{len(benchmarks)}] Running {benchmark}...")
        
        # Set hardware visibility based on benchmark type
        current_env = env.copy()
        if "cpu/" in benchmark:
            # Hide GPU from CPU benchmarks to force CPU usage
            current_env["CUDA_VISIBLE_DEVICES"] = ""
            # Some other libs use these
            current_env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"
        elif "gpu/" in benchmark:
            # Ensure GPU is visible (just in case it was hidden)
            if "CUDA_VISIBLE_DEVICES" in current_env:
                del current_env["CUDA_VISIBLE_DEVICES"]
        
        try:
            # Run the benchmark script
            # We use sys.executable to ensure we use the same python interpreter (and its venv)
            subprocess.run([sys.executable, script_path], env=current_env, check=True)
        except subprocess.CalledProcessError as e:
            print(f"Error running {benchmark}: {e}")
        except KeyboardInterrupt:
            print("\nSuite interrupted by user.")
            break
            
    print("\n=== All Benchmarks Completed ===")
    
    # Consolidate results automatically
    try:
        consolidate_results(base_dir)
    except Exception as e:
        print(f"Note: Could not consolidate results: {e}")
        
    print(f"Consolidated results can be found in: {os.path.join(base_dir, 'results', 'all_benchmarks.csv')}")

if __name__ == "__main__":
    run_all_benchmarks()
