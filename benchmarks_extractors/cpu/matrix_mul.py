import os
import sys
import time
import numpy as np
import multiprocessing

# Force CPU usage for CPU benchmarks and restrict numpy thread pool before imports
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"

# Add parent directory to path for monitor import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

try:
    BENCHMARK_DURATION = float(os.environ.get("BENCHMARK_DURATION", "120.0"))
except ValueError:
    BENCHMARK_DURATION = 120.0

def matrix_mul_worker(duration):
    # Enforce single-threaded numpy in worker to ensure strict core-pinning control
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
    os.environ["NUMEXPR_NUM_THREADS"] = "1"
    
    size = 2000
    a = np.random.rand(size, size).astype(np.float64)
    b = np.random.rand(size, size).astype(np.float64)
    
    start_time = time.time()
    while time.time() - start_time < duration:
        _ = a @ b

def run_benchmark(cores, duration):
    print(f"Running Parallel Matrix Multiplication task for {duration:.1f} seconds on {cores} core(s)...")
    
    start_time = time.time()
    
    processes = []
    for i in range(cores):
        p = multiprocessing.Process(target=matrix_mul_worker, args=(duration,))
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
    print("=== CPU Matrix Multiplication Benchmark ===")
    print("This benchmark stresses the ALU/FPU with dense matrix multiplication in parallel.")
    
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
    
    monitor = PowerMonitor("cpu_matrix_mul")
    monitor.start()
    
    try:
        run_benchmark(cores=cores, duration=BENCHMARK_DURATION)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
