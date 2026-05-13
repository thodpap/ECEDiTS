# Benchmark Extractors

This suite is designed to profile the power consumption of CPU and GPU components under various stress conditions. The goal is to provide a diverse set of workloads that reflect different architectural bottlenecks, enabling accurate power prediction modeling.

## Directory Structure
- `cpu/`: Contains benchmarks targeting the Central Processing Unit.
- `gpu/`: Contains benchmarks targeting the Graphics Processing Unit.
- `results/`: Automatically stores the profiling data in JSON/CSV format.

## Analytical Selection of Benchmarks

### CPU Benchmarks

1.  **Dense Matrix Multiplication (`matrix_mul.py`)**
    - **Intensity:** High Compute (Floating Point), Moderate Memory.
    - **Rationale:** This is a classic "Linpack-style" workload. It stresses the ALU (Arithmetic Logic Unit) and FPU (Floating Point Unit) via SIMD instructions (AVX/NEON). It is highly predictable and represents heavy numerical workloads like scientific simulations or ML inference on CPU.
    - **Duration:** Configured to run for ~15-30 minutes.

2.  **Memory Stress & Cache Thrashing (`memory_stress.py`)**
    - **Intensity:** High Memory Bandwidth, Low Compute.
    - **Rationale:** This benchmark performs large-scale array allocations, copies, and random accesses. It is designed to saturate the memory bus and stress the L3 cache and RAM. Power consumption here is driven more by the memory controller and DRAM than the core compute units.
    - **Duration:** Configured to run for ~15-30 minutes.

3.  **Prime Search / Logical Stress (`prime_search.py`)**
    - **Intensity:** Integer Compute, Branch Heavy.
    - **Rationale:** Searching for large primes involve heavy integer arithmetic and frequent conditional branching. This stresses the branch predictor and the integer pipeline, which often has different power profiles compared to floating-point heavy tasks.
    - **Duration:** Configured to run for ~15-30 minutes.

### GPU Benchmarks

1.  **Deep Learning Matrix Ops (`gpu_matrix_mul.py`)**
    - **Intensity:** Peak TFLOPS, High Power.
    - **Rationale:** Uses PyTorch to perform massive matrix multiplications on the GPU. This is intended to push the GPU to its thermal and power limits, stressing the Tensor Cores (NVIDIA) or AMX (Apple).
    - **Duration:** Configured to run for ~15-30 minutes.

2.  **VRAM Bandwidth & Transfer (`gpu_memory_stress.py`)**
    - **Intensity:** VRAM Bandwidth, PCIE Transfer.
    - **Rationale:** This benchmark focuses on moving large datasets between the CPU and GPU and performing memory-bound operations within the VRAM. It helps isolate the power cost of data movement versus active computation.
    - **Duration:** Configured to run for ~15-30 minutes.

## Data Collection
Each benchmark automatically monitors:
- **Interval:** Every 10 seconds.
- **Metrics:** Power (Watts) for CPU/GPU, Hardware Name, Temperature (where available), and Completion Time.
- **Coverage:** On Linux, CPU power typically reflects the "Package" power (cores + memory controller). On macOS, it reflects the SOC or Package power.
- **Platforms:** Compatible with Ubuntu Linux (via RAPL/NVIDIA-SMI) and macOS (via powermetrics).

## Usage
Navigate to the desired folder and run the python script. You will be prompted to press Enter to begin the profiling session.
