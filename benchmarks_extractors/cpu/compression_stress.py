import os
import sys
import time
import zlib
import secrets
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

def compression_worker(duration, chunk_size):
    data = secrets.token_bytes(chunk_size)
    start_time = time.time()
    while time.time() - start_time < duration:
        # High compression level to stress CPU
        compressed = zlib.compress(data, level=9)
        _ = zlib.decompress(compressed)

def run_benchmark(cores, duration):
    # 10MB chunk per worker
    chunk_size = 10 * 1024 * 1024
    print(f"Running Parallel Compression Stress task for {duration:.1f} seconds on {cores} core(s)...")
    
    start_time = time.time()
    
    processes = []
    for i in range(cores):
        p = multiprocessing.Process(target=compression_worker, args=(duration, chunk_size))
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
    print("=== CPU Compression Stress Benchmark ===")
    print("This benchmark stresses the integer pipeline and cache with zlib compression in parallel.")
    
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
    
    monitor = PowerMonitor("cpu_compression")
    monitor.start()
    
    try:
        run_benchmark(cores=cores, duration=BENCHMARK_DURATION)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
