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

    print(f"Found {len(csv_files)} individual benchmark runs. Consolidating...")

    all_data = []
    header = None

    for file_path in csv_files:
        try:
            with open(file_path, 'r', newline='') as f:
                reader = csv.reader(f)
                file_header = next(reader)
                if header is None:
                    header = file_header
                
                for row in reader:
                    all_data.append(row)
        except Exception as e:
            print(f"Error reading {file_path}: {e}")

    if not all_data:
        print("No data found in CSV files.")
        return

    # Write consolidated file
    with open(output_file, 'w', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(all_data)

    print(f"✅ Successfully consolidated into: {output_file}")
    print(f"Total records: {len(all_data)}")

def run_all_benchmarks():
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
