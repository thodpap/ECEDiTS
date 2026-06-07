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
    scale = float(os.environ.get("BENCHMARK_WORK_SCALE", "1.0"))
except ValueError:
    scale = 1.0

# Calibrated workload: 11760 iterations of memory operations (equivalent to 490 per core on 24-core CPU) takes ~120s on standard 24-core CPU
TOTAL_WORK = max(1, int(11760 * scale))

def memory_stress_worker(work_units, size):
    # Enforce single-threaded numpy in worker to ensure strict core-pinning control
    os.environ["OMP_NUM_THREADS"] = "1"
    os.environ["MKL_NUM_THREADS"] = "1"
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["VECLIB_MAXIMUM_THREADS"] = "1"
    os.environ["NUMEXPR_NUM_THREADS"] = "1"
    
    # Pre-allocate large buffers (scaled per worker)
    data1 = np.random.rand(size).astype(np.float32)
    data2 = np.empty_like(data1)
    
    for _ in range(work_units):
        # Perform memory-heavy operations: copy, shuffle, roll
        np.copyto(data2, data1)
        data1 += 0.001
        # Random access pattern to stress TLB and cache
        indices = np.random.randint(0, size, size // 100)
        _ = data1[indices]

def run_benchmark(cores):
    # Scale buffer size per worker to avoid OOM, but keep it large enough to exceed L3 cache
    # 32 million float32 is ~128MB, which easily exceeds typical CPU cache sizes.
    worker_size = 32 * 1024 * 1024
    total_work = TOTAL_WORK
    # Distribute workload as evenly as possible across cores
    work_per_core = [total_work // cores] * cores
    for i in range(total_work % cores):
        work_per_core[i] += 1
    
    print(f"Running Parallel Memory Stress task ({total_work} work units, distributed across {cores} core(s))...")
    
    start_time = time.time()
    
    processes = []
    for i in range(cores):
        p = multiprocessing.Process(target=memory_stress_worker, args=(work_per_core[i], worker_size))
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
    print(f"\nCompleted {total_work} memory stress iterations in {duration_seconds:.2f}s")

def main():
    print("=== CPU Memory Stress Benchmark ===")
    print("This benchmark stresses RAM bandwidth and the memory controller in parallel.")
    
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
    
    monitor = PowerMonitor("cpu_memory_stress")
    monitor.start()
    
    try:
        run_benchmark(cores=cores)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
