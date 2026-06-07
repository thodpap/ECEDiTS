import os
import sys
import time
import torch

# Add parent directory to path for monitor import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

try:
    BENCHMARK_DURATION = float(os.environ.get("BENCHMARK_DURATION", "120.0"))
except ValueError:
    BENCHMARK_DURATION = 120.0

def run_benchmark(duration):
    if torch.cuda.is_available():
        device = torch.device("cuda")
        print("Using CUDA device.")
    elif torch.backends.mps.is_available():
        device = torch.device("mps")
        print("Using MPS device.")
    else:
        print("No GPU acceleration (CUDA/MPS) found. Falling back to CPU (not ideal for this benchmark).")
        device = torch.device("cpu")

    size = 8192
    
    print(f"Running GPU Matrix Multiplication task for {duration:.1f} seconds...")
    
    a = torch.randn(size, size, device=device)
    b = torch.randn(size, size, device=device)
    
    start_time = time.time()
    i = 0
    while time.time() - start_time < duration:
        _ = torch.matmul(a, b)
        if device.type == 'cuda':
            torch.cuda.synchronize()
        i += 1
        
        if i % 20 == 0:
            elapsed = time.time() - start_time
            print(f"Progress: {i} iterations | Elapsed: {elapsed:.1f}s", end='\r')
    
    duration_seconds = time.time() - start_time
    print(f"\nCompleted {i} iterations in {duration_seconds:.2f}s")

def main():
    print("=== GPU Matrix Multiplication Benchmark ===")
    print("This benchmark stresses the GPU cores (Tensor/CUDA/MPS) with large matrix ops.")
    
    if os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
        input("Press Enter to start...")
    
    monitor = PowerMonitor("gpu_matrix_mul")
    monitor.start()
        
    try:
        run_benchmark(duration=BENCHMARK_DURATION)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
