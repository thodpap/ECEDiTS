import os
import sys
import time
import multiprocessing

# Force CPU usage for CPU benchmarks
os.environ["CUDA_VISIBLE_DEVICES"] = ""

# Add parent directory to path for monitor import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

try:
    BENCHMARK_DURATION = float(os.environ.get("BENCHMARK_DURATION", "120.0"))
except ValueError:
    BENCHMARK_DURATION = 120.0

RANGE_START = 10**8

def is_prime(n):
    if n < 2: return False
    if n == 2: return True
    if n % 2 == 0: return False
    for i in range(3, int(n**0.5) + 1, 2):
        if n % i == 0:
            return False
    return True

def prime_search_worker(start_n, duration):
    start_time = time.time()
    n = start_n
    primes_found = 0
    while time.time() - start_time < duration:
        if is_prime(n):
            primes_found += 1
        n += 1

def run_benchmark(cores, duration):
    print(f"Running Parallel Prime Search task for {duration:.1f} seconds on {cores} core(s)...")
    
    start_time = time.time()
    
    processes = []
    for i in range(cores):
        start_n = RANGE_START + i * 10_000_000
        p = multiprocessing.Process(target=prime_search_worker, args=(start_n, duration))
        p.start()
        processes.append(p)
        
    try:
        while any(p.is_alive() for p in processes):
            elapsed = time.time() - start_time
            print(f"Elapsed: {elapsed:.0f}s | Active Cores: {cores}", end='\r')
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nTerminating worker processes...")
        for p in processes:
            p.terminate()
        for p in processes:
            p.join()
        raise KeyboardInterrupt
        
    for p in processes:
        p.join()
    
    duration_seconds = time.time() - start_time
    print(f"\nCompleted benchmark in {duration_seconds:.2f}s")

def main():
    print("=== CPU Prime Search Benchmark ===")
    print("This benchmark stresses the integer pipeline and branch predictor in parallel.")
    
    if os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
        input("Press Enter to start...")
        
    try:
        try:
            default_cores = len(os.sched_getaffinity(0))
        except AttributeError:
            default_cores = multiprocessing.cpu_count()
        cores = int(os.environ.get("BENCHMARK_CORES", str(default_cores)))
    except ValueError:
        try:
            cores = len(os.sched_getaffinity(0))
        except AttributeError:
            cores = multiprocessing.cpu_count()
    
    monitor = PowerMonitor("cpu_prime_search")
    monitor.start()
    
    try:
        run_benchmark(cores=cores, duration=BENCHMARK_DURATION)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
