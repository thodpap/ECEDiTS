# 🔌 Watt Prediction Testing Suite

This directory contains the verification pipeline for validating the physical hardware-aware power consumption models used in the **ECEDiTS Local Orchestrator Bidding Agent**. It tests how accurately the agent can predict the average power draw (Watts) of CPU and GPU workloads when migrating them across heterogeneous hardware platforms.

---

## 📂 Contents
*   [watt_prediction_simulator.py](file:///home/nikosthedev/Desktop/ECEDiTS/watt_prediction_testing/watt_prediction_simulator.py): The main evaluation script. It queries a local LLM to extract the workload parallel fraction $p$, calculates dynamic utilizations and Amdahl active duty cycles, and tests all reference-to-target permutations.
*   [unveiled_findings_analysis.md](file:///home/nikosthedev/Desktop/ECEDiTS/watt_prediction_testing/unveiled_findings_analysis.md): A deep‑dive architectural analysis of the physical power formulas and execution dynamics.
*   [prediction_report.md](file:///home/nikosthedev/Desktop/ECEDiTS/watt_prediction_testing/prediction_report.md): The generated markdown report detailing the MAPE (Mean Absolute Percentage Error) comparisons and case studies for each benchmark.
*   [prediction_results_comparison.csv](file:///home/nikosthedev/Desktop/ECEDiTS/watt_prediction_testing/prediction_results_comparison.csv): The raw predicted and actual power values for all permuted hardware combinations.

---

## ⚙️ How the Power Simulator Works
The simulator abandons the **Linear Power Scaling Fallacy** (which assumes power scales proportionally with core or performance ratios) and implements a **TDP and Duty-Cycle-Aware Power Scaling Model**:

1.  **Static vs. Dynamic Splits**: Idle power baselines ($P_{\text{idle}}$) are subtracted from measured power to isolate dynamic workload activity.
2.  **TDP Capping**: Predicted power is mathematically capped at the physical Thermal Design Power ($\text{TDP}_{\text{tgt}}$) ceiling of the target processor.
3.  **Amdahl Duty Cycle Scaling**: If a workload is highly sequential, a faster target machine finishes the parallel blocks quickly but spends more time idling. This drops the active core duty cycle, causing average dynamic power to decrease on faster hardware:
    $$\text{Duty Cycle Ratio} = \frac{1}{(1 - p) \times S + p}$$

---

## 📈 Key Findings & The Memory-Stall Telemetry Anomaly
During exhaustive permutation cross-validation, the model demonstrated:
-   **Compute-Bound Success**: Severe error reductions for math-intensive workloads (e.g., CPU matrix multiplication MAPE fell from **63.2% to 3.9%**).
-   **The Memory-Stall Anomaly**: For memory-bound/bandwidth-bound workloads (`cpu_memory_stress`, `gpu_memory_stress`), the hardware-aware model overpredicted target power. 

### Why the Anomaly Happens
When threads are memory-bound, the processor cores spend a large percentage of execution cycles stalled waiting for DRAM/VRAM transactions. During these stalls, the silicon enters low-power sleep states, drawing very little dynamic power even though core allocation is high. This demonstrates that a complete bidding agent must evaluate both core counts and **workload intensity profiles** (Compute-bound vs. Memory-bound) to predict power scaling accurately.

---

## 🚀 How to Run the Simulator
Run the simulator from this directory:
```bash
python3 watt_prediction_simulator.py
```
This will:
1. Connect to your local Ollama runtime.
2. Load workload source files.
3. Perform the cross-validation simulation.
4. Re-generate the reports, comparison CSV, and exhaustive scaling plots.
