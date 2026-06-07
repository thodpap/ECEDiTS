import os
import sys
import time
import torch

# Add parent directory to path for monitor import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

try:
    scale = float(os.environ.get("BENCHMARK_WORK_SCALE", "1.0"))
except ValueError:
    scale = 1.0

# Calibrated workload: 1800 matrix multiplications takes ~120s on standard modern GPU (like RTX 5060 Ti)
num_iterations = max(1, int(1800 * scale))

def run_benchmark(num_iterations):
    device = torch.device("cpu")
    if torch.cuda.is_available():
        try:
            # Test compatibility by running a simple GPU operation
            _ = torch.zeros(1, device="cuda")
            device = torch.device("cuda")
            print("Using CUDA device.")
        except RuntimeError as e:
            if "no kernel image is available" in str(e).lower() or "not compatible" in str(e).lower():
                print("⚠️  PyTorch/CUDA version mismatch: installed PyTorch does not support this GPU's compute capability.")
                print("Falling back to CPU...")
            else:
                raise e
    elif torch.backends.mps.is_available():
        device = torch.device("mps")
        print("Using MPS device.")
    else:
        print("No GPU acceleration (CUDA/MPS) found. Falling back to CPU (not ideal for this benchmark).")

    size = 8192
    
    print(f"Running GPU Matrix Multiplication task ({num_iterations} work units)...")
    
    a = torch.randn(size, size, device=device)
    b = torch.randn(size, size, device=device)
    
    start_time = time.time()
    for i in range(1, num_iterations + 1):
        _ = torch.matmul(a, b)
        if device.type == 'cuda':
            torch.cuda.synchronize()
            
        if i % 20 == 0:
            elapsed = time.time() - start_time
            print(f"Progress: {i}/{num_iterations} iterations | Elapsed: {elapsed:.1f}s", end='\r')
    
    duration_seconds = time.time() - start_time
    print(f"\nCompleted {num_iterations} iterations in {duration_seconds:.2f}s")

def main():
    print("=== GPU Matrix Multiplication Benchmark ===")
    print("This benchmark stresses the GPU cores (Tensor/CUDA/MPS) with large matrix ops.")
    
    if os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
        input("Press Enter to start...")
    
    monitor = PowerMonitor("gpu_matrix_mul")
    monitor.start()
        
    try:
        run_benchmark(num_iterations=num_iterations)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
