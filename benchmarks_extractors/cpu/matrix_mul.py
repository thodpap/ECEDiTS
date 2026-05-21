import os
import sys

# Force CPU usage for CPU benchmarks
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import time
import numpy as np

# Add parent directory to path for monitor import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

def run_benchmark(duration_minutes=20):
    size = 4000
    iterations = 0
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)
    
    print(f"Running Matrix Multiplication (Compute Intensive) for ~{duration_minutes} minutes...")
    
    a = np.random.rand(size, size).astype(np.float64)
    b = np.random.rand(size, size).astype(np.float64)
    
    while time.time() < end_time:
        _ = a @ b
        iterations += 1
        if iterations % 10 == 0:
            elapsed = time.time() - start_time
            remaining = end_time - time.time()
            print(f"Progress: {elapsed:.0f}s / {duration_minutes*60}s | Iterations: {iterations}", end='\r')

def main():
    print("=== CPU Matrix Multiplication Benchmark ===")
    print("This benchmark stresses the ALU/FPU with dense matrix multiplication.")
    
    if os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
        input("Press Enter to start...")
    
    monitor = PowerMonitor("cpu_matrix_mul")
    monitor.start()
    
    try:
        run_benchmark(duration_minutes=20)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
