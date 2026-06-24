# 🔌 Watt Prediction Testing Suite

This directory contains the verification pipeline for validating the physical hardware-aware power consumption models used in the **ECEDiTS Local Orchestrator Bidding Agent**. It tests how accurately the agent can predict the average power draw (Watts) of CPU and GPU workloads when migrating them across heterogeneous hardware platforms.

---

## 📂 Contents
*   [watt_prediction_simulator.py](file:///home/nikosthedev/Desktop/ECEDiTS/watt_prediction_testing/watt_prediction_simulator.py): The main evaluation script. It queries the **P & RAM Predictor Agent** to estimate $p$ and uses the **Score Extraction Agent** to extract hardware scores from PassMark/Nanoreview databases, performing a true pairwise reference-to-target Amdahl-scaling simulation.
*   [unveiled_findings_analysis.md](file:///home/nikosthedev/Desktop/ECEDiTS/watt_prediction_testing/unveiled_findings_analysis.md): A deep‑dive architectural analysis of the physical power formulas and execution dynamics.
*   [prediction_report.md](file:///home/nikosthedev/Desktop/ECEDiTS/watt_prediction_testing/prediction_report.md): The generated markdown report detailing the MAPE (Mean Absolute Percentage Error) comparisons and case studies for each benchmark.
*   [prediction_results_comparison.csv](file:///home/nikosthedev/Desktop/ECEDiTS/watt_prediction_testing/prediction_results_comparison.csv): The raw predicted and actual power values for all permuted hardware combinations.

---

## ⚙️ How the Power Simulator Works
The simulator abandons the **Linear Power Scaling Fallacy** (which assumes power scales proportionally with core or performance ratios) and implements a **TDP and Duty-Cycle-Aware Power Scaling Model** without any proxy MLPs or hardcoded mappings:

1.  **Static vs. Dynamic Splits**: Idle power baselines ($P_{\text{idle}}$) are subtracted from measured power to isolate dynamic workload activity.
2.  **TDP Capping**: Predicted power is mathematically capped at the physical Thermal Design Power ($\text{TDP}_{\text{tgt}}$) ceiling of the target processor.
3.  **Amdahl Duty Cycle Scaling**: If a workload is highly sequential, a faster target machine finishes the parallel blocks quickly but spends more time idling. This drops the active core duty cycle, causing average dynamic power to decrease on faster hardware:
    $$\text{Duty Cycle Ratio} = \frac{1}{(1 - p) \times S + p}$$

For every pair of Reference $\to$ Target runs, the dynamic power is scaled using the performance speedup ($S = \text{Score}_{\text{tgt}} / \text{Score}_{\text{ref}}$) and the core allocation ratio.

---

## 📈 Key Findings
Using the pure Amdahl scaling model with the two agents yields highly physical predictions:
*   **CPU Matrix Multiplication**: MAPE of **22.0%** (improved from 29.1%).
*   **GPU Memory Stress**: MAPE of **91.6%** (improved from 394.9%).
*   **GPU Matrix Multiplication**: MAPE of **142.1%** (improved from 249.3%).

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

