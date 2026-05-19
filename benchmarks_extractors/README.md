# ECEDiTS Benchmark Extractors

This suite is a high-fidelity hardware profiling system designed to quantify the power-performance relationship of various computational architectures. It provides the foundational telemetry data used to train the ECEDiTS energy-aware scheduling models.

## 🏗️ The "Smart" Data Strategy

To support collaborative research, the suite implements a **Collision-Proof Multi-User Architecture**.

### 1. Git-Safe Contributions
Instead of writing to a single shared file (which causes Git merge conflicts), every benchmark run generates a unique pair of files:
- **JSON Metadata**: `{benchmark}_results.json` containing exhaustive telemetry and hardware state.
- **CSV Fragment**: `{benchmark}_{timestamp}.csv` used for high-speed data aggregation.

### 2. Hierarchical Hardware Mapping
Results are automatically organized into a semantic directory tree:
`results/raw/CPU_Model__GPU_Model/`

This structure allows researchers to push data from hundreds of different machines into the same repository. Git treats these as separate files, enabling a seamless "push-and-merge" workflow for the whole team.

### 3. Automated Consolidation
The `run_all.py` script features an inlined consolidation engine. It recursively scans the hierarchy and rebuilds `all_benchmarks.csv` locally, ensuring your master analysis table is always up-to-date with the latest community-contributed data.

---

## 🧠 Benchmark Theory & Rationale

We have selected a "Sufficient Set" of 8 benchmarks. This selection is mathematically designed to isolate and stress the primary architectural bottlenecks of modern silicon. By profiling these extremes, our ML models can accurately predict power for *any* intermediate workload.

### CPU Profiles: The Four Pillars
1.  **Dense Matrix Multiplication (`matrix_mul.py`)**
    *   **Focus:** Peak FP32/FP64 TFLOPS (ALU/FPU).
    *   **Theory:** Stresses the SIMD units (AVX-512/NEON). This represents the "Maximum Sustained Power" floor for scientific computing.
2.  **Memory Stress (`memory_stress.py`)**
    *   **Focus:** Memory Controller & Bus Bandwidth.
    *   **Theory:** Saturates the RAM interface with large-scale non-contiguous copies. This isolates the power cost of the Data Fabric vs. the execution cores.
3.  **Prime Search (`prime_search.py`)**
    *   **Focus:** Integer Pipeline & Branch Prediction.
    *   **Theory:** A branch-heavy, logic-dense workload. It exposes the efficiency of the front-end fetch/decode units and the cost of pipeline stalls.
4.  **Compression & Recursion (`compression_stress.py` / `recursion_stress.py`)**
    *   **Focus:** L1/L2/L3 Cache Locality & Stack Management.
    *   **Theory:** These "Mixed" workloads simulate real-world application logic. Compression stresses data locality, while Recursion stresses the hardware stack and context switching.

### GPU Profiles: The Specialized Engines
1.  **Deep Learning Ops (`gpu_matrix_mul.py`)**
    *   **Focus:** Tensor Cores & Thermal Limits.
    *   **Theory:** Pushes specialized AI silicon to its peak power draw. Essential for training accuracy on GPU-bound tasks.
2.  **VRAM & Bus Bandwidth (`gpu_memory_stress.py`)**
    *   **Focus:** PCIe Transfer & Interconnect Latency.
    *   **Theory:** Measures the energy cost of moving data between Host (CPU) and Device (GPU). This is often the hidden "energy thief" in distributed systems.
3.  **FFT Signal Processing (`gpu_fft_stress.py`)**
    *   **Focus:** Strided Memory Access & Complex Arithmetic.
    *   **Theory:** Stresses the GPU's ability to handle high-entropy math and non-linear memory patterns common in signal processing and cryptography.

---

## 📊 Telemetry Precision

Each run captures a multi-dimensional data point every 10 seconds:
- **Instantaneous Power (Watts):** Captured via RAPL (Intel/AMD), NVIDIA-SMI, or Apple powermetrics.
- **Peak RAM Usage (MB):** Tracked via RSS monitoring. Crucial for the ECEDiTS "Fit-Check" scheduling logic.
- **Watts History:** A temporal sequence allowing our GNN/CNN models to learn the "Power Signature" of different algorithms.

## 🚀 Execution
```bash
# Setup dependencies
./setup_benchmarks.sh

# Run full suite (Auto-Consolidates results)
python3 run_all.py
```
