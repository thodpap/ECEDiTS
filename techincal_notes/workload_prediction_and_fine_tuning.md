# Workload Prediction Engine & Model Fine-Tuning

This document details the Machine Learning layers used to estimate transaction resource requirements in ECEDiTS: the Dynamic Power Predictor MLP and the Static Workload Analyzer LLM (`p-and-ram-tuned-ministral`).

---

## 1. Dynamic Power Predictor MLP (`best_mlp.pt`)
While Amdahl's Law predicts execution speedup, calculating the physical operating cost of a transaction requires predicting the power consumption (kW) drawn by the host during execution.
- **Model Structure:** A Multi-Layer Perceptron (MLP) trained in PyTorch.
- **Inputs:** The network receives worker hardware benchmarks (PassMark/OpenCL scores), core counts, workload parallelizable fraction $p$, and target CPU/GPU utilization.
- **Output:** Predicted average power draw (kilowatts) during workload execution.
- **Integration:** The serialized model file (`best_mlp.pt`) is loaded at startup by the `find_price.py` pricing agent. The orchestrator queries the model dynamically to compute electricity-related cost parameters for bidding.

---

## 2. Static Workload Analyzer (`p-and-ram-tuned-ministral`)
To automate Amdahl's parallelizable fraction $p$ and peak memory usage ($RAM$) predictions without developer annotations, we fine-tune a local large language model.

### Fine-Tuning Pipeline:
1. **Base Model:** `unsloth/Ministral-3-3B-Instruct-2512` (highly efficient 3B instruction-tuned model).
2. **Technique:** **QLoRA (Quantized Low-Rank Adaptation)** in 4-bit precision.
   - Lowers VRAM footprint to under 6GB, enabling training on standard consumer GPUs.
   - Target modules: `q_proj`, `k_proj`, `v_proj`, `o_proj`, `gate_proj`, `up_proj`, `down_proj`.
3. **Training Parameters:**
   - Epochs: 6.0
   - Optimizer: `adamw_8bit`
   - Learning Rate: `2e-4`
   - Context Length: 4096 tokens

---

## 3. Resolving the GPU Tensor Core Discrepancy Natively
As detailed in the GPU scaling evolution notes, Geekbench OpenCL scores fail to represent Tensor Core capabilities, leading to an underestimation of desktop GPU speeds (resulting in an 84.3% error in matrix multiplications).

### Reverting Heuristic Hacks
Instead of adding brittle regex keyword matching inside the pricing logic (`find_price.py`), the codebase was kept clean:
- Reverted all manual quadratic modifications (`ratio ** 2.0`).
- Re-aligned the system to standard Amdahl's Law scaling.

### Dataset Alignment Strategy
We solved the scaling mismatch at the data level by instructing the Gemini dataset generator (`generate_synthetic_dataset.py`) to align its target answers:
- **Batch #6 (ML/DL workloads):** Consists of PyTorch/TensorFlow scripts with matrix multiplications (`matmul`, `Conv2d`, `Linear`).
- **Instructions:** We explicitly prompt the generator to output very high parallelizable fractions ($p \in [0.95, 0.99]$) for these workloads.
- **The Concept:** A high parallel fraction $p$ minimizes the sequential portion of Amdahl's Law ($1 - p$), causing the execution time prediction to scale almost entirely with the hardware ratio $S$. By teaching the model to output a near-perfect parallelizable fraction $p$ for deep learning workloads, we allow the speedup ratio to scale fully, resolving the underestimation mathematically.
- **The Output:** The LLM learns to identify imports of `torch` and calls to `matmul` or `nn.Module` and dynamically yields higher $p$ and $RAM$ values. This aligns prediction error back down to ~3% without modifications to the scheduling scripts.
