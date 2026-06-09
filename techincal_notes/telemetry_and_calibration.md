# Telemetry Framework and Benchmark Calibration

This document details the architecture of the telemetry logging system (`monitor.py`) and the methodology behind the calibration of the benchmark suite in ECEDiTS.

---

## 1. Power and Energy Telemetry Architecture
To predict and verify power consumption (in kilowatts) during execution, the system captures real-time physical indicators from CPU, GPU, and memory subsystems.

### CPU Energy Monitoring via Intel RAPL
Running benchmarks inside isolated Docker containers restricts access to standard hardware counters. To bypass this, we implemented low-level hooks into **Intel RAPL (Running Average Power Limit)** interfaces:
- **Interface Path:** `/sys/class/powercap/intel-rapl`
- **Methodology:** RAPL exposes energy micro-joule counters. By polling these counters at high frequencies ($f = 10\text{ Hz}$) and computing the difference between consecutive reads, the system measures CPU socket-level power consumption:
  $$P_{\text{CPU}} = \frac{E(t_2) - E(t_1)}{t_2 - t_1}$$

### GPU Telemetry
GPU metrics are extracted using the **NVIDIA System Management Interface (NVML)** wrapper or `nvidia-smi` parser:
- **Metrics Collected:** GPU Core Temperature, active Power Draw (Watts), VRAM utilization, and Graphics Clock Speed.

### System-Level Discharge (Battery Discharge / Mains Power)
On mobile client workers (e.g. laptops), the battery discharge rate is parsed from `/sys/class/power_supply/` to track total host power draw.

---

## 2. Automated Permission Escalation
By default, Docker containers run with restricted security privileges and cannot read CPU RAPL directories (which are owned by `root`).
To solve this cleanly:
- We created a script `fix_permissions.sh` that sets read permissions recursively on `/sys/class/powercap/intel-rapl/` on the host side.
- This script runs prior to starting Docker workers, ensuring that containerized processes can gather energy metrics without needing to run the containers in insecure `--privileged` mode.

---

## 3. The Workload Calibration Shift (~120s Tasks)

### The Short-Duration Loop Problem
The initial benchmark scripts ran in brief loops (under 10 seconds). This approach generated highly inaccurate power and speed metrics due to modern processor power management states:
1. **Turbo Boost Behavior:** Modern CPUs and GPUs execute transient tasks using boost frequencies (e.g., Intel PL2 power state), drawing maximum current and performing calculations at speeds they cannot sustain.
2. **Thermal Throttling Lag:** The GPU/CPU die temperatures require time to rise. Transient runs do not trigger thermal throttling.
3. **Transient Noise:** Startup overhead (loading Python libraries, importing PyTorch, initializing CUDA contexts) occupies a large fraction of the total execution time of short runs.

```
Frequency (GHz)
   ▲
   │   +------------+   <- Peak Turbo Boost (PL2) - Short Workload
   │   │            │
   │   │            +----------------------------+ <- Thermal Throttling (PL1) - Steady State
   │   │                                         │
   +───┴─────────────────────────────────────────┴─────────────► Time (s)
       0            10                           120
```

### The 120-Second Steady-State Calibration
To capture reliable telemetry data representing long-running transactions, we restructured all benchmark tasks (matrix multiplications, FFT operations, CPU prime searches, recursion stresses) to run as sustained, heavy workloads taking **approximately 120 seconds**:
- **sustained Heat & Power:** By maintaining maximum load for 2 minutes, we force the hardware to settle into its steady-state thermal and power profile (PL1 power limit).
- **Reduced Startup Noise:** A 2-second CUDA context initialization overhead represents only 1.6% of a 120s benchmark, down from 20% in a 10s benchmark.
- **Improved Prediction Accuracy:** telemetries collected during steady-state runs match real production deployment profiles, resulting in higher prediction model accuracy.
