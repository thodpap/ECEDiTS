import os
import sys

# Force CPU usage for CPU benchmarks
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import time

# Add parent directory to path for monitor import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

def is_prime(n):
    if n < 2: return False
    if n == 2: return True
    if n % 2 == 0: return False
    for i in range(3, int(n**0.5) + 1, 2):
        if n % i == 0:
            return False
    return True

def run_benchmark(duration_minutes=20):
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)
    
    print(f"Running Prime Search (Branch/Integer Intensive) for ~{duration_minutes} minutes...")
    
    current_num = 10**8 # Start with large numbers
    primes_found = 0
    
    while time.time() < end_time:
        if is_prime(current_num):
            primes_found += 1
        current_num += 1
        
        if current_num % 1000 == 0:
            elapsed = time.time() - start_time
            print(f"Progress: {elapsed:.0f}s / {duration_minutes*60}s | Primes: {primes_found}", end='\r')

def main():
    print("=== CPU Prime Search Benchmark ===")
    print("This benchmark stresses the integer pipeline and branch predictor.")
    
    if os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
        input("Press Enter to start...")
    
    monitor = PowerMonitor("cpu_prime_search")
    monitor.start()
    
    try:
        run_benchmark(duration_minutes=20)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
