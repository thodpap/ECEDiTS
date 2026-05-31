import os
import sys
import time
import torch

# Add parent directory to path for monitor import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

def run_benchmark(duration_minutes=20):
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
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)
    
    print(f"Running GPU Matrix Multiplication (Compute Intensive) for ~{duration_minutes} minutes...")
    
    a = torch.randn(size, size, device=device)
    b = torch.randn(size, size, device=device)
    
    iterations = 0
    while time.time() < end_time:
        _ = torch.matmul(a, b)
        if device.type == 'cuda':
            torch.cuda.synchronize()
        elif device.type == 'mps':
            # MPS doesn't have a direct synchronize in the same way, but most ops are sync or have internal sync
            pass
            
        iterations += 1
        if iterations % 20 == 0:
            elapsed = time.time() - start_time
            print(f"Progress: {elapsed:.0f}s / {duration_minutes*60}s | Iterations: {iterations}", end='\r')

def main():
    print("=== GPU Matrix Multiplication Benchmark ===")
    print("This benchmark stresses the GPU cores (Tensor/CUDA/MPS) with large matrix ops.")
    
    if os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
        input("Press Enter to start...")
    
    monitor = PowerMonitor("gpu_matrix_mul")
    monitor.start()
    
    try:
        run_benchmark(duration_minutes=20)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
