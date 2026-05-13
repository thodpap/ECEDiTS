import os
import sys
import time
import numpy as np

# Add parent directory to path for monitor import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

def run_benchmark(duration_minutes=20):
    # Large arrays to exceed L3 cache and stress RAM
    size = 256 * 1024 * 1024 # ~2GB of floats
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)
    
    print(f"Running Memory Stress (Bandwidth Intensive) for ~{duration_minutes} minutes...")
    
    # Pre-allocate large buffers
    data1 = np.random.rand(size).astype(np.float32)
    data2 = np.empty_like(data1)
    
    iterations = 0
    while time.time() < end_time:
        # Perform memory-heavy operations: copy, shuffle, roll
        np.copyto(data2, data1)
        data1 += 0.001
        # Random access pattern to stress TLB and cache
        indices = np.random.randint(0, size, size // 100)
        _ = data1[indices]
        
        iterations += 1
        if iterations % 5 == 0:
            elapsed = time.time() - start_time
            print(f"Progress: {elapsed/60:.2f}m / {duration_minutes}m | Iterations: {iterations}", end='\r')

def main():
    print("=== CPU Memory Stress Benchmark ===")
    print("This benchmark stresses RAM bandwidth and the memory controller.")
    input("Press Enter to start...")
    
    monitor = PowerMonitor("cpu_memory_stress")
    monitor.start()
    
    try:
        run_benchmark(duration_minutes=20)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
