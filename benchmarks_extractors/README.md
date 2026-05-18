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
    - **Rationale:** Stresses ALU/FPU via SIMD (AVX/NEON). Represents numerical simulations.
    - **Duration:** ~20 minutes.

2.  **Memory Stress & Cache Thrashing (`memory_stress.py`)**
    - **Intensity:** High Memory Bandwidth, Low Compute.
    - **Rationale:** Saturates memory bus and L3 cache via large-scale copies and random access.
    - **Duration:** ~20 minutes.

3.  **Prime Search / Logical Stress (`prime_search.py`)**
    - **Intensity:** Integer Compute, Branch Heavy.
    - **Rationale:** Stresses the integer pipeline and branch predictor via prime factorization.
    - **Duration:** ~20 minutes.

4.  **Compression Stress (`compression_stress.py`) [NEW]**
    - **Intensity:** Mixed Integer, High Cache Traffic.
    - **Rationale:** Uses high-level zlib compression (Level 9) to stress both the core logic and memory alignment.
    - **Duration:** ~5 minutes.

5.  **Recursion Stress (`recursion_stress.py`) [NEW]**
    - **Intensity:** High Branching, Stack Intensive.
    - **Rationale:** Calculates deep Fibonacci sequences to stress the hardware stack and branch prediction accuracy.
    - **Duration:** ~5 minutes.

### GPU Benchmarks

1.  **Deep Learning Matrix Ops (`gpu_matrix_mul.py`)**
    - **Intensity:** Peak TFLOPS, High Power.
    - **Rationale:** Pushes Tensor Cores / Compute Units to thermal limits via massive matrix ops.
    - **Duration:** ~20 minutes.

2.  **VRAM Bandwidth & Transfer (`gpu_memory_stress.py`)**
    - **Intensity:** VRAM Bandwidth, PCIE Transfer.
    - **Rationale:** Isolate power cost of data movement between host and device.
    - **Duration:** ~20 minutes.

3.  **FFT Signal Processing (`gpu_fft_stress.py`) [NEW]**
    - **Intensity:** High Complex Math, Memory Strided Access.
    - **Rationale:** Uses 2D Fast Fourier Transforms to stress complex number arithmetic and non-contiguous memory patterns.
    - **Duration:** ~5 minutes.

## Data Collection
Each benchmark automatically monitors:
- **Interval:** Every 10 seconds.
- **Metrics:** Power (Watts), Hardware Name, Temperature, **Peak RAM Usage (MB)**, and Completion Time.
- **Platforms:** Ubuntu Linux (RAPL/NVIDIA-SMI) and macOS (powermetrics).

## Usage
Run the unified script to execute the entire suite:
```bash
python3 run_all.py
```
Or run individual scripts in the `cpu/` or `gpu/` folders.

## Execution Time Estimates
To complete a full profiling session using the automated `run_all.py` script, it will take approximately **6,900 seconds** (~1 hour and 55 minutes).

| Benchmark | Type | Primary Stress Target | Duration (Seconds) |
| :--- | :--- | :--- | :--- |
| **Matrix Multiplication** | CPU | ALU/FPU (SIMD) | 1200s |
| **Memory Stress** | CPU | RAM Bandwidth / L3 Cache | 1200s |
| **Prime Search** | CPU | Integer Pipeline / Branching | 1200s |
| **Deep Learning Ops** | GPU | Tensor Cores / Peak Power | 1200s |
| **VRAM Bandwidth** | GPU | PCIE Bus / Memory Transfer | 1200s |
| **Compression Stress** | CPU | Mixed Integer / Data Local | 300s |
| **Recursion Stress** | CPU | Stack Depth / Branch Logic | 300s |
| **FFT Signal Processing**| GPU | Complex Math / Stride Pattern | 300s |
| **Total Estimated Time** | | | **~6900s** |
