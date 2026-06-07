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

# Calibrated workload: 56000 2D FFT transforms takes ~120s on standard modern GPU
num_iterations = max(1, int(56000 * scale))

def run_benchmark(num_iterations):
    device = None
    if torch.cuda.is_available():
        try:
            # Test compatibility by running a simple GPU operation
            _ = torch.zeros(1, device="cuda")
            device = torch.device("cuda")
        except RuntimeError as e:
            if "no kernel image is available" in str(e).lower() or "not compatible" in str(e).lower():
                print("⚠️  PyTorch/CUDA version mismatch: installed PyTorch does not support this GPU's compute capability.")
            else:
                raise e
    elif torch.backends.mps.is_available():
        device = torch.device("mps")

    if device is None:
        print("No compatible GPU acceleration (CUDA/MPS) found. Skipping GPU FFT stress.")
        return

    # Large complex tensor for FFT
    size = 4096
    
    print(f"Running GPU FFT Stress task ({num_iterations} work units)...")
    
    x = torch.randn(size, size, device=device, dtype=torch.complex64)
    
    start_time = time.time()
    for i in range(1, num_iterations + 1):
        # 2D FFT
        _ = torch.fft.fft2(x)
        
        if device.type == 'cuda':
            torch.cuda.synchronize()
            
        if i % 1000 == 0:
            elapsed = time.time() - start_time
            print(f"Progress: {i}/{num_iterations} iterations | Elapsed: {elapsed:.1f}s", end='\r')
            
    duration_seconds = time.time() - start_time
    print(f"\nCompleted {num_iterations} iterations in {duration_seconds:.2f}s")

def main():
    print("=== GPU FFT Stress Benchmark ===")
    print("This benchmark stresses GPU complex math performance and global memory access.")
    
    if os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
        input("Press Enter to start...")
    
    monitor = PowerMonitor("gpu_fft_stress")
    monitor.start()
        
    try:
        run_benchmark(num_iterations=num_iterations)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
