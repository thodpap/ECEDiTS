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
    scale = float(os.environ.get("BENCHMARK_WORK_SCALE", "1.0"))
except ValueError:
    scale = 1.0

# Calibrated workload: 222,000,000 candidates (equivalent to 9,250,000 per core on 24-core CPU) takes ~120s on standard 24-core CPU
TOTAL_RANGE_SIZE = max(1, int(222000000 * scale))
RANGE_START = 10**8

def is_prime(n):
    if n < 2: return False
    if n == 2: return True
    if n % 2 == 0: return False
    for i in range(3, int(n**0.5) + 1, 2):
        if n % i == 0:
            return False
    return True

def prime_search_worker(range_start, range_end):
    primes_found = 0
    for n in range(range_start, range_end):
        if is_prime(n):
            primes_found += 1

def run_benchmark(cores):
    total_range_size = TOTAL_RANGE_SIZE
    # Distribute range sizes as evenly as possible across cores
    range_sizes = [total_range_size // cores] * cores
    for i in range(total_range_size % cores):
        range_sizes[i] += 1

    print(f"Running Parallel Prime Search task ({total_range_size} candidates, distributed across {cores} core(s))...")
    
    start_time = time.time()
    
    processes = []
    current_start = RANGE_START
    for i in range(cores):
        range_end = current_start + range_sizes[i]
        p = multiprocessing.Process(target=prime_search_worker, args=(current_start, range_end))
        p.start()
        processes.append(p)
        current_start = range_end
        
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
    print(f"\nCompleted prime search over {total_range_size} candidates in {duration_seconds:.2f}s")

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
        run_benchmark(cores=cores)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
