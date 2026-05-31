import os
import sys

# Force CPU usage for CPU benchmarks
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import time

# Add parent directory to path for monitor import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

def fib(n):
    if n <= 1: return n
    return fib(n-1) + fib(n-2)

def run_benchmark(duration_minutes=5):
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)
    
    print(f"Running Recursion Stress (Stack/Branch Intensive) for ~{duration_minutes} minutes...")
    
    iterations = 0
    while time.time() < end_time:
        # Calculate a moderate fibonacci to keep stack deep but not crash
        _ = fib(32)
        
        iterations += 1
        elapsed = time.time() - start_time
        print(f"Progress: {elapsed:.0f}s / {duration_minutes*60}s | Iterations: {iterations}", end='\r')

def main():
    print("=== CPU Recursion Stress Benchmark ===")
    print("This benchmark stresses the branch predictor and stack management.")
    
    if os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
        input("Press Enter to start...")
    
    monitor = PowerMonitor("cpu_recursion")
    monitor.start()
    
    try:
        run_benchmark(duration_minutes=5)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
