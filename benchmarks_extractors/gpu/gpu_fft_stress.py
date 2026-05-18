import os
import sys
import time
import torch

# Add parent directory to path for monitor import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

def run_benchmark(duration_minutes=5):
    if torch.cuda.is_available():
        device = torch.device("cuda")
    elif torch.backends.mps.is_available():
        device = torch.device("mps")
    else:
        print("No GPU acceleration found.")
        return

    # Large complex tensor for FFT
    size = 4096
    start_time = time.time()
    end_time = start_time + (duration_minutes * 60)
    
    print(f"Running GPU FFT Stress (Signal Processing/Complex Ops) for ~{duration_minutes} minutes...")
    
    x = torch.randn(size, size, device=device, dtype=torch.complex64)
    
    iterations = 0
    while time.time() < end_time:
        # 2D FFT
        _ = torch.fft.fft2(x)
        
        if device.type == 'cuda':
            torch.cuda.synchronize()
            
        iterations += 1
        if iterations % 50 == 0:
            elapsed = time.time() - start_time
            print(f"Progress: {elapsed:.0f}s / {duration_minutes*60}s | Iterations: {iterations}", end='\r')

def main():
    print("=== GPU FFT Stress Benchmark ===")
    print("This benchmark stresses GPU complex math performance and global memory access.")
    
    if os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
        input("Press Enter to start...")
    
    monitor = PowerMonitor("gpu_fft_stress")
    monitor.start()
    
    try:
        run_benchmark(duration_minutes=5)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
