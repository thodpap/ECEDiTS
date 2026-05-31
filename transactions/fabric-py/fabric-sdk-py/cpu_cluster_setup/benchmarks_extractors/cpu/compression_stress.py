import os
import sys

# Force CPU usage for CPU benchmarks
os.environ["CUDA_VISIBLE_DEVICES"] = ""

import time
import zlib
import secrets

# Add parent directory to path for monitor import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

def run_benchmark(duration_minutes=5):
    # Generate ~50MB of random data to compress
    chunk_size = 50 * 1024 * 1024
    data = secrets.token_bytes(chunk_size)
    
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)
    
    print(f"Running Compression Stress (Integer/Data Heavy) for ~{duration_minutes} minutes...")
    
    iterations = 0
    while time.time() < end_time:
        # High compression level to stress CPU
        compressed = zlib.compress(data, level=9)
        _ = zlib.decompress(compressed)
        
        iterations += 1
        elapsed = time.time() - start_time
        print(f"Progress: {elapsed:.0f}s / {duration_minutes*60}s | Iterations: {iterations}", end='\r')

def main():
    print("=== CPU Compression Stress Benchmark ===")
    print("This benchmark stresses the integer pipeline and cache with zlib compression.")
    
    if os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
        input("Press Enter to start...")
    
    monitor = PowerMonitor("cpu_compression")
    monitor.start()
    
    try:
        run_benchmark(duration_minutes=5)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
