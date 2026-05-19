import os
import subprocess
import sys
import time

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
        
        try:
            # Run the benchmark script
            # We use sys.executable to ensure we use the same python interpreter (and its venv)
            subprocess.run([sys.executable, script_path], env=env, check=True)
        except subprocess.CalledProcessError as e:
            print(f"Error running {benchmark}: {e}")
        except KeyboardInterrupt:
            print("\nSuite interrupted by user.")
            break
            
    print("\n=== All Benchmarks Completed ===")
    
    # Consolidate results automatically
    try:
        sys.path.append(base_dir)
        from consolidate_results import consolidate
        consolidate()
    except Exception as e:
        print(f"Note: Could not consolidate results: {e}")
        
    print(f"Consolidated results can be found in: {os.path.join(base_dir, 'results', 'all_benchmarks.csv')}")

if __name__ == "__main__":
    run_all_benchmarks()
