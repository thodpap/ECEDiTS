import os
import sys
import time
import torch

# Add parent directory to path for monitor import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

def run_benchmark(num_iterations=120000):
    try:
        scale = float(os.environ.get("BENCHMARK_WORK_SCALE", "1.0"))
    except ValueError:
        scale = 1.0
    num_iterations = max(1, int(num_iterations * scale))

    if torch.cuda.is_available():
        device = torch.device("cuda")
    elif torch.backends.mps.is_available():
        device = torch.device("mps")
    else:
        print("No GPU acceleration found.")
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
        run_benchmark(num_iterations=120000)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
