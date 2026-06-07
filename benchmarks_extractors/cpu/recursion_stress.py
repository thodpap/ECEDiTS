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

# Calibrated workload: 430 calls to fib(32) takes ~120s on standard 24-core CPU
WORK_UNITS_PER_CORE = max(1, int(430 * scale))

def fib(n):
    if n <= 1: return n
    return fib(n-1) + fib(n-2)

def recursion_worker(work_units):
    for _ in range(work_units):
        # Calculate a moderate fibonacci to keep stack deep but not crash
        _ = fib(32)

def run_benchmark(cores):
    total_work = WORK_UNITS_PER_CORE * cores
    print(f"Running Parallel Recursion Stress task ({total_work} work units, {WORK_UNITS_PER_CORE} per core) on {cores} core(s)...")
    
    start_time = time.time()
    
    processes = []
    for i in range(cores):
        p = multiprocessing.Process(target=recursion_worker, args=(WORK_UNITS_PER_CORE,))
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
    print(f"\nCompleted {total_work} fib(32) calls in {duration_seconds:.2f}s")

def main():
    print("=== CPU Recursion Stress Benchmark ===")
    print("This benchmark stresses the branch predictor and stack management in parallel.")
    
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
    
    monitor = PowerMonitor("cpu_recursion")
    monitor.start()
    
    try:
        run_benchmark(cores=cores)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
