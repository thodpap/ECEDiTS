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

# Calibrated workload: 220 iterations of VRAM allocations and bus transfers takes ~120s
num_iterations = max(1, int(220 * scale))

def run_benchmark(num_iterations):
    if torch.cuda.is_available():
        device = torch.device("cuda")
    elif torch.backends.mps.is_available():
        device = torch.device("mps")
    else:
        print("No GPU acceleration found.")
        return

    # Large tensor to stress VRAM and Bus
    size = 100 * 1024 * 1024 # ~400MB per tensor
    
    print(f"Running GPU Memory Stress task ({num_iterations} work units)...")
    
    start_time = time.time()
    for i in range(1, num_iterations + 1):
        # 1. Create on CPU
        cpu_tensor = torch.randn(size)
        
        # 2. Transfer to GPU (Stress PCIE / Interconnect)
        gpu_tensor = cpu_tensor.to(device)
        
        # 3. Perform memory-bound op on GPU
        gpu_tensor = gpu_tensor * 2.0
        
        # 4. Transfer back to CPU
        _ = gpu_tensor.to("cpu")
        
        # 5. Clear memory
        del gpu_tensor
        if device.type == 'cuda':
            torch.cuda.empty_cache()
            
        if i % 5 == 0:
            elapsed = time.time() - start_time
            print(f"Progress: {i}/{num_iterations} iterations | Elapsed: {elapsed:.1f}s", end='\r')
            
    duration_seconds = time.time() - start_time
    print(f"\nCompleted {num_iterations} iterations in {duration_seconds:.2f}s")

def main():
    print("=== GPU Memory Stress Benchmark ===")
    print("This benchmark stresses GPU VRAM bandwidth and CPU-GPU transfer (Bus).")
    
    if os.environ.get("BENCHMARK_NON_INTERACTIVE") != "1":
        input("Press Enter to start...")
    
    monitor = PowerMonitor("gpu_memory_stress")
    monitor.start()
        
    try:
        run_benchmark(num_iterations=num_iterations)
    except KeyboardInterrupt:
        print("\nBenchmark interrupted by user.")
    finally:
        monitor.stop()

if __name__ == "__main__":
    main()
