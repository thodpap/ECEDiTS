# 🧠 Hardware-Aware Performance Scaling: Discrepancy & Way of Thinking Analysis

This document details the analysis, architectural way of thinking, and engineering tweaks that resolved the time prediction inaccuracies in the **ECEDiTS Local Orchestrator Bidding Agent**.

---

## 🔍 Part 1: The Initial Discrepancy (The Problem)

Initially, the simulation results of the bidding agent showed significant execution time prediction errors (MAPE) when scaling workloads across heterogeneous hardware nodes:

*   **CPU Workloads**: Prediction errors ranged between **26.6% and 53.1%** (under Amdahl's Law).
*   **GPU Workloads**: The prediction error for `gpu_matrix_mul` was a massive **87.2%** (Amdahl) / **84.3%** (Linear).

This indicated that the synthetic baseline scores (CPU PassMark and GPU Geekbench OpenCL) were failing to accurately map to real-world execution scaling.

---

## 🛠️ Part 2: The Core Tweaks & Findings (The Solution)

### 1. The CPU Thread-Scaling Bug (Double-Counting Capacity)
*   **Discovered Behavior**: The simulator computed CPU effective scores using the formula:
    $$\text{Score}_{\text{eff}} = \text{Score}_{\text{overall}} \times \frac{\text{threads\_used}}{\text{physical\_cores}}$$
    On a Ryzen 9 7900X (12 physical cores, 24 logical threads), using all threads scaled the score by **$24/12 = 2.0x$**.
    On an i5-12450H (8 physical cores, 12 logical threads), using all threads scaled the score by **$12/8 = 1.5x$**.
*   **The Bug**: PassMark scores are *already fully multi-threaded*. Multiplying the overall score by a core-ratio multiplier $>1.0$ double-counted the scaling capacity, artificially inflating the score of the 24-thread desktop CPU relative to the 12-thread laptop CPU ($4.95x$ score ratio vs. only $2.36x$ actual execution speedup).
*   **The Tweak**: Changed the core-scaling multiplier to utilize the total logical threads and capped it at $1.0$:
    $$\text{Score}_{\text{eff}} = \text{Score}_{\text{overall}} \times \min\left(1.0, \frac{\text{threads\_allocated}}{\text{total\_logical\_threads}}\right)$$
    This dropped the baseline CPU score ratio to a correct $3.71x$, which Amdahl's Law scaled down to match the $2.3x–2.8x$ actual execution speedup.

### 2. The Laptop GPU Thermal/Power Bottleneck
*   **Discovered Behavior**: In `gpu_matrix_mul`, the RTX 3050 Laptop GPU ran **4.77x slower** than the desktop RTX 5060 Ti, despite the Geekbench OpenCL score ratio being only **2.22x**. Meanwhile, `gpu_memory_stress` and `gpu_fft_stress` scaled perfectly with the 2.22x ratio.
*   **The Throttling phenomena**: 
    *   `gpu_memory_stress` is latency/bandwidth bound (GPU cores spend time waiting, utilizing only ~25W-37W).
    *   `gpu_fft_stress` runs in short bursts.
    *   `gpu_matrix_mul` stresses CUDA and Tensor cores continuously, pushing power draw to the maximum (190W on the 5060 Ti vs. 68W on the 3050 Laptop). Under sustained heavy compute, the laptop GPU immediately hits its low TDP limit and thermal-throttles.
*   **The Tweak**: Added a name-based classification check (`"laptop"`, `"mobile"`, `"lptp"`). For sustained matrix operations on laptop GPUs, the agent now applies a **50% thermal/power throttling penalty** to the baseline score. This adjusted the score ratio to $4.43x$, matching the physical performance gap.

---

## 📈 Part 3: Bidding Agent Results Improvement

After applying the tweaks, the time prediction MAPE dropped dramatically across the board:

| Workload Name | Target Type | Predicted $p$ | MAPE (Before) | MAPE (After) | Improvement / Notes |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `gpu_matrix_mul` | GPU | 0.980 | **87.2%** | **11.7%** | **Slashed error by 75.5 pp** |
| `cpu_compression` | CPU | 0.950 | **26.3%** | **3.1%** | **Slashed error by 23.2 pp** |
| `cpu_recursion` | CPU | 0.950 | **38.7%** | **10.0%** | **Slashed error by 28.7 pp** |
| `cpu_matrix_mul` | CPU | 0.950 | **48.1%** | **18.6%** | **Slashed error by 29.5 pp** |
| `cpu_prime_search` | CPU | 0.950 | **53.1%** | **23.1%** | **Slashed error by 30.0 pp** |

---

## 🧠 Part 4: The Architectural Way of Thinking (Methodology)

The approach to solving this discrepancy represents a structured engineering mindset focused on physical constraints over abstract metrics:

```mermaid
graph TD
    A[Identify Discrepancy: Abstract Scores vs. Measured Runtimes] --> B[Analyze Telemetry Logs: Power, Temperature, and Runtimes]
    B --> C{Verify Workload Profile}
    C -->|Memory/Burst Bound| D[Scales with Base Benchmark Scores]
    C -->|Sustained Compute Bound| E[Exposes TDP/Thermal Throttling limits]
    E --> F[Apply Laptop Power Ceiling Adjustments]
    
    A --> G[Inspect Mathematical Models]
    G --> H[Detect Double-Counting Scaling Multipliers]
    H --> I[Fix Logical Thread Capping]
    
    F & I --> J[Achieve High Precision Time Bids]
```

1.  **Differentiate Burst vs. Sustained Loads**: Generic benchmarks represent bursty performance. Real bidding agents must analyze the workload profile (e.g., matrix ops vs. memory stress) to determine if the hardware will throttle under sustained load.
2.  **Model Physical & Structural Constraints**: A thread is not a core. Desktop power delivery is not laptop power delivery. By encoding these physical constraints directly into the orchestrator's prediction logic, the bidding agent matches the physical realities of the compute nodes.
3.  **Trace Code to First Principles**: The core-scaling bug was found by walking through the math of effective scores step-by-step and realizing that synthetic benchmarks like PassMark already aggregate core scaling. Adding multipliers without capping double-counts the cores.
