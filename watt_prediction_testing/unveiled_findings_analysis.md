# 🧠 Hardware-Aware Power Scaling: Discrepancy & Way of Thinking Analysis

This document details the analysis, physical system principles, and architectural way of thinking that resolved the power prediction inaccuracies in the **ECEDiTS Local Orchestrator Bidding Agent**.

---

## 🔍 Part 1: The Linear Power Fallacy (The Problem)

In simple orchestrator models, power consumption is assumed to scale linearly with performance or core allocation:
*   **CPU Workloads**: Assuming power scales linearly with allocated cores:
    $$P_{\text{tgt}} = P_{\text{ref}} \times \frac{C_{\text{tgt}}}{C_{\text{ref}}}$$
*   **GPU Workloads**: Assuming power scales linearly with raw hardware benchmark scores (Geekbench OpenCL ratio):
    $$P_{\text{tgt}} = P_{\text{ref}} \times \frac{\text{Score}_{\text{tgt}}}{\text{Score}_{\text{ref}}}$$

In practice, applying this linear fallacy introduces massive prediction errors:
1.  **Low-to-High Scaling (Underprediction)**: Scaling from a 12-core laptop CPU (i5-12450H consuming ~45W) to a 24-thread desktop CPU (Ryzen 9 7900X consuming ~163W) yields a prediction of only 90.1W ($45 \times 24/12$). This represents an underprediction of **45%**, which can result in severe power grid overloading or unexpected thermal failures on target worker nodes.
2.  **High-to-Low Scaling (Overprediction)**: Scaling from the desktop CPU (~163W) to the laptop CPU (~45W) yields a prediction of 81.7W ($163 \times 12/24$). This overpredicts power by **81%**, which artificially inflates power bids, leading the local orchestrator to reject perfectly viable laptop resource bids due to a false power-capacity warning.

---

## 🛠️ Part 2: The Core Physical Principles (The Solution)

To resolve this, we modeled the power consumption of execution devices based on three physical building blocks:

### 1. Partitioning Static (Idle) vs. Dynamic Power
No device consumes 0 Watts at idle. Part of the measured power is baseline overhead (leakage current, motherboard components, cooling fans, and GPU board logic):
$$P = P_{\text{idle}} + P_{\text{dynamic}}$$
*   **Measured Baselines**:
    *   **AMD Ryzen 9 7900X node**: $P_{\text{idle}} \approx 17.0\text{ W}$
    *   **Intel i5-12450H node**: $P_{\text{idle}} \approx 8.0\text{ W}$
    *   **RTX 5060 Ti GPU**: $P_{\text{idle}} \approx 20.0\text{ W}$
    *   **RTX 3050 Laptop GPU**: $P_{\text{idle}} \approx 5.0\text{ W}$
Dynamic power scales with performance capacity and core utilization, but static power remains fixed.

### 2. Thermal Design Power (TDP) Capping
Every processor has a physical TDP ceiling beyond which power delivery is restricted:
*   **Ryzen 9 7900X**: $\text{TDP} = 170\text{ W}$
*   **i5-12450H**: $\text{TDP} = 45\text{ W}$
*   **RTX 5060 Ti**: $\text{TDP} = 190\text{ W}$
*   **RTX 3050 Laptop**: $\text{TDP} = 68\text{ W}$

Any scaling model must cap the predicted power at the target device's physical TDP limit:
$$P_{\text{pred}} = \min(P_{\text{idle, tgt}} + P_{\text{dynamic, pred}}, \text{TDP}_{\text{tgt}})$$

### 3. Amdahl-Aware Active Duty Cycle Scaling
When a workload contains sequential portions (represented by $p < 1.0$), it cannot fully saturate a faster target processor. Consequently:
*   The hardware finishes parallel blocks faster but spends a higher fraction of the total execution time waiting for single-threaded segments.
*   This drops the average dynamic core activity duty cycle, causing a corresponding drop in average dynamic power.
We model this using the **Duty Cycle Ratio** derived from the performance ratio $S$:
$$\text{Duty Cycle Ratio} = \frac{\text{Actual Speedup}}{S} = \frac{1}{(1 - p) \times S + p}$$

By multiplying the reference utilization by the duty cycle ratio and core utilization ratio, we calculate a highly precise target utilization:
$$\text{Utilization}_{\text{tgt}} = \text{Utilization}_{\text{ref}} \times \text{Duty Cycle Ratio} \times \text{Core Utilization Ratio}$$
$$P_{\text{dynamic, pred}} = \text{Utilization}_{\text{tgt}} \times (\text{TDP}_{\text{tgt}} - P_{\text{idle, tgt}})$$

---

## 🧠 Part 3: The Architectural Way of Thinking (Methodology)

This methodology focuses on translating structural code bottlenecks and hardware limits into physical power bounds:

```mermaid
graph TD
    A[Analyze Source Code via LLM] --> B[Extract Parallelizable Fraction p]
    C[Fetch Hardware Specs: TDP, Idle, Scores] --> D[Calculate Performance Ratio S]
    B & D --> E[Compute Duty Cycle Ratio]
    F[Reference Power Telemetry] --> G[Extract Reference Dynamic Utilization]
    G & E --> H[Predict Target Dynamic Utilization]
    H --> I[Add Baseline Idle Power]
    I --> J[Apply target TDP Ceiling Cap]
    J --> K[Precise Power Bids]
```

By encoding these physical limits, the local orchestrator can make bids that remain tightly aligned with physical thermal ceilings, preventing failures and maximizing scheduling efficiency.
