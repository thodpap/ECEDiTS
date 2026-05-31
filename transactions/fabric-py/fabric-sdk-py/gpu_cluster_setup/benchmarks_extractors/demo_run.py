import os
import sys
import time

# Force CPU usage
os.environ["CUDA_VISIBLE_DEVICES"] = ""
os.environ["BENCHMARK_NON_INTERACTIVE"] = "1"

# Add parent directory for monitor
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from monitor import PowerMonitor

def is_prime(n):
    if n < 2: return False
    for i in range(2, int(n**0.5) + 1):
        if n % i == 0: return False
    return True

def main():
    monitor = PowerMonitor("demo_cpu_benchmark")
    monitor.start()
    
    print("Starting 5-second demo benchmark...")
    start = time.time()
    count = 0
    while time.time() - start < 5:
        is_prime(1000000 + count)
        count += 1
    
    monitor.stop()
    print("Demo complete. Checking results...")

if __name__ == "__main__":
    main()
