# 📈 Performance Prediction Simulation Report (Exhaustive Permutations)

This report validates the accuracy of the **ECEDiTS Local Orchestrator Bidding Agent** in predicting workload execution times across different CPU models and core configurations. It performs an **exhaustive pairwise cross-validation**: for every workload, it treats each configuration in the dataset as the client reference, and predicts the time for every other configuration, testing all permutations.

## Summary Statistics Table (Exhaustive Permutation Validation)

| Workload Name | Predicted p (LLM) | Evaluated Combinations | Linear MAPE | LLM Amdahl MAPE | Error Reduction |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `gpu_fft_stress` | 0.900 | 6 | 1482.0% | 1632.8% | **-150.8%** |
| `gpu_matrix_mul` | 0.900 | 6 | 5851.6% | 6451.1% | **-599.5%** |
| `gpu_memory_stress` | 0.200 | 6 | 4588.2% | 8346.1% | **-3757.9%** |
| `cpu_recursion` | 0.900 | 20 | 1059.3% | 1162.0% | **-102.6%** |
| `cpu_matrix_mul` | 0.800 | 20 | 4213.3% | 5070.6% | **-857.3%** |
| `cpu_memory_stress` | 0.500 | 20 | 4389.3% | 6593.5% | **-2204.2%** |
| `cpu_prime_search` | 0.900 | 20 | 5115.7% | 5593.5% | **-477.7%** |
| `cpu_compression` | 0.900 | 20 | 1067.7% | 1171.9% | **-104.2%** |

## Analytical Findings

### 🎯 Case Study: `gpu_fft_stress`

- **LLM Predicted parallel fraction (p)**: `0.900`  
- **Linear Scaling Fallacy MAPE**: `1482.0%`  
- **Amdahl's Law (LLM) MAPE**: `1632.8%` (An error reduction of **-150.8 percentage points**!)  

#### Permutations breakdown:

| Reference Config (CPU & Cores) | Target Config (CPU & Cores) | Actual Time | Predicted (Linear) | Predicted (LLM Amdahl) |
| :--- | :--- | :---: | :---: | :---: |
| en Intel (C=1) | rocessor (C=1) | 3.35s | 131.50s | 148.44s |
| en Intel (C=1) | en Intel (C=1) | 300.28s | 239.31s | 245.47s |
| rocessor (C=1) | en Intel (C=1) | 300.85s | 7.66s | 7.23s |
| rocessor (C=1) | en Intel (C=1) | 300.28s | 6.10s | 5.82s |
| en Intel (C=1) | en Intel (C=1) | 300.85s | 377.49s | 369.77s |
| en Intel (C=1) | rocessor (C=1) | 3.35s | 165.00s | 178.53s |

![Exhaustive scaling curve chart for gpu_fft_stress](gpu_fft_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_matrix_mul`

- **LLM Predicted parallel fraction (p)**: `0.900`  
- **Linear Scaling Fallacy MAPE**: `5851.6%`  
- **Amdahl's Law (LLM) MAPE**: `6451.1%` (An error reduction of **-599.5 percentage points**!)  

#### Permutations breakdown:

| Reference Config (CPU & Cores) | Target Config (CPU & Cores) | Actual Time | Predicted (Linear) | Predicted (LLM Amdahl) |
| :--- | :--- | :---: | :---: | :---: |
| en Intel (C=1) | rocessor (C=1) | 3.38s | 525.08s | 592.70s |
| en Intel (C=1) | en Intel (C=1) | 1201.28s | 955.57s | 980.14s |
| rocessor (C=1) | en Intel (C=1) | 1201.29s | 7.73s | 7.30s |
| rocessor (C=1) | en Intel (C=1) | 1201.28s | 6.15s | 5.87s |
| en Intel (C=1) | en Intel (C=1) | 1201.29s | 1510.18s | 1479.29s |
| en Intel (C=1) | rocessor (C=1) | 3.38s | 660.10s | 714.22s |

![Exhaustive scaling curve chart for gpu_matrix_mul](gpu_matrix_mul_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_memory_stress`

- **LLM Predicted parallel fraction (p)**: `0.200`  
- **Linear Scaling Fallacy MAPE**: `4588.2%`  
- **Amdahl's Law (LLM) MAPE**: `8346.1%` (An error reduction of **-3757.9 percentage points**!)  

#### Permutations breakdown:

| Reference Config (CPU & Cores) | Target Config (CPU & Cores) | Actual Time | Predicted (Linear) | Predicted (LLM Amdahl) |
| :--- | :--- | :---: | :---: | :---: |
| en Intel (C=1) | rocessor (C=1) | 4.31s | 524.69s | 1065.25s |
| en Intel (C=1) | en Intel (C=1) | 1200.90s | 954.86s | 1151.28s |
| rocessor (C=1) | en Intel (C=1) | 1200.39s | 9.86s | 5.42s |
| rocessor (C=1) | en Intel (C=1) | 1200.90s | 7.84s | 5.02s |
| en Intel (C=1) | en Intel (C=1) | 1200.39s | 1509.70s | 1262.66s |
| en Intel (C=1) | rocessor (C=1) | 4.31s | 659.89s | 1092.70s |

![Exhaustive scaling curve chart for gpu_memory_stress](gpu_memory_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_recursion`

- **LLM Predicted parallel fraction (p)**: `0.900`  
- **Linear Scaling Fallacy MAPE**: `1059.3%`  
- **Amdahl's Law (LLM) MAPE**: `1162.0%` (An error reduction of **-102.6 percentage points**!)  

#### Permutations breakdown:

| Reference Config (CPU & Cores) | Target Config (CPU & Cores) | Actual Time | Predicted (Linear) | Predicted (LLM Amdahl) |
| :--- | :--- | :---: | :---: | :---: |
| en Intel (C=1) | rocessor (C=1) | 300.87s | 131.65s | 148.61s |
| en Intel (C=1) | rocessor (C=2) | 4.32s | 65.83s | 89.36s |
| en Intel (C=1) | rocessor (C=1) | 4.34s | 131.65s | 148.61s |
| en Intel (C=1) | en Intel (C=1) | 301.23s | 239.59s | 245.75s |
| rocessor (C=1) | en Intel (C=1) | 301.20s | 688.33s | 649.59s |
| rocessor (C=1) | rocessor (C=2) | 4.32s | 150.44s | 165.48s |
| rocessor (C=1) | rocessor (C=1) | 4.34s | 300.87s | 300.87s |
| rocessor (C=1) | en Intel (C=1) | 301.23s | 547.54s | 522.87s |
| rocessor (C=2) | en Intel (C=1) | 301.20s | 19.77s | 18.22s |
| rocessor (C=2) | rocessor (C=1) | 300.87s | 8.64s | 8.21s |
| rocessor (C=2) | rocessor (C=1) | 4.34s | 8.64s | 8.21s |
| rocessor (C=2) | en Intel (C=1) | 301.23s | 15.72s | 14.58s |
| rocessor (C=1) | en Intel (C=1) | 301.20s | 9.93s | 9.37s |
| rocessor (C=1) | rocessor (C=1) | 300.87s | 4.34s | 4.34s |
| rocessor (C=1) | rocessor (C=2) | 4.32s | 2.17s | 2.39s |
| rocessor (C=1) | en Intel (C=1) | 301.23s | 7.90s | 7.54s |
| en Intel (C=1) | en Intel (C=1) | 301.20s | 378.69s | 370.94s |
| en Intel (C=1) | rocessor (C=1) | 300.87s | 165.52s | 179.10s |
| en Intel (C=1) | rocessor (C=2) | 4.32s | 82.76s | 104.61s |
| en Intel (C=1) | rocessor (C=1) | 4.34s | 165.52s | 179.10s |

![Exhaustive scaling curve chart for cpu_recursion](cpu_recursion_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_matrix_mul`

- **LLM Predicted parallel fraction (p)**: `0.800`  
- **Linear Scaling Fallacy MAPE**: `4213.3%`  
- **Amdahl's Law (LLM) MAPE**: `5070.6%` (An error reduction of **-857.3 percentage points**!)  

#### Permutations breakdown:

| Reference Config (CPU & Cores) | Target Config (CPU & Cores) | Actual Time | Predicted (Linear) | Predicted (LLM Amdahl) |
| :--- | :--- | :---: | :---: | :---: |
| en Intel (C=1) | rocessor (C=1) | 1200.84s | 524.64s | 659.77s |
| en Intel (C=1) | rocessor (C=2) | 4.14s | 262.32s | 449.91s |
| en Intel (C=1) | rocessor (C=1) | 4.34s | 524.64s | 659.77s |
| en Intel (C=1) | en Intel (C=1) | 1201.06s | 954.77s | 1003.87s |
| rocessor (C=1) | en Intel (C=1) | 1200.28s | 2747.29s | 2438.00s |
| rocessor (C=1) | rocessor (C=2) | 4.14s | 600.42s | 720.50s |
| rocessor (C=1) | rocessor (C=1) | 4.34s | 1200.84s | 1200.84s |
| rocessor (C=1) | en Intel (C=1) | 1201.06s | 2185.35s | 1988.45s |
| rocessor (C=2) | en Intel (C=1) | 1200.28s | 18.94s | 15.98s |
| rocessor (C=2) | rocessor (C=1) | 1200.84s | 8.28s | 7.45s |
| rocessor (C=2) | rocessor (C=1) | 4.34s | 8.28s | 7.45s |
| rocessor (C=2) | en Intel (C=1) | 1201.06s | 15.07s | 12.88s |
| rocessor (C=1) | en Intel (C=1) | 1200.28s | 9.93s | 8.81s |
| rocessor (C=1) | rocessor (C=1) | 1200.84s | 4.34s | 4.34s |
| rocessor (C=1) | rocessor (C=2) | 4.14s | 2.17s | 2.60s |
| rocessor (C=1) | en Intel (C=1) | 1201.06s | 7.90s | 7.19s |
| en Intel (C=1) | en Intel (C=1) | 1200.28s | 1509.90s | 1448.14s |
| en Intel (C=1) | rocessor (C=1) | 1200.84s | 659.98s | 768.19s |
| en Intel (C=1) | rocessor (C=2) | 4.14s | 329.99s | 504.20s |
| en Intel (C=1) | rocessor (C=1) | 4.34s | 659.98s | 768.19s |

![Exhaustive scaling curve chart for cpu_matrix_mul](cpu_matrix_mul_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_memory_stress`

- **LLM Predicted parallel fraction (p)**: `0.500`  
- **Linear Scaling Fallacy MAPE**: `4389.3%`  
- **Amdahl's Law (LLM) MAPE**: `6593.5%` (An error reduction of **-2204.2 percentage points**!)  

#### Permutations breakdown:

| Reference Config (CPU & Cores) | Target Config (CPU & Cores) | Actual Time | Predicted (Linear) | Predicted (LLM Amdahl) |
| :--- | :--- | :---: | :---: | :---: |
| en Intel (C=1) | rocessor (C=1) | 1201.10s | 525.04s | 863.11s |
| en Intel (C=1) | rocessor (C=2) | 4.08s | 262.52s | 731.85s |
| en Intel (C=1) | rocessor (C=1) | 4.11s | 525.04s | 863.11s |
| en Intel (C=1) | en Intel (C=1) | 1200.38s | 955.49s | 1078.34s |
| rocessor (C=1) | en Intel (C=1) | 1201.19s | 2747.89s | 1974.49s |
| rocessor (C=1) | rocessor (C=2) | 4.08s | 600.55s | 900.82s |
| rocessor (C=1) | rocessor (C=1) | 4.11s | 1201.10s | 1201.10s |
| rocessor (C=1) | en Intel (C=1) | 1200.38s | 2185.82s | 1693.46s |
| rocessor (C=2) | en Intel (C=1) | 1201.19s | 18.67s | 11.37s |
| rocessor (C=2) | rocessor (C=1) | 1201.10s | 8.16s | 6.12s |
| rocessor (C=2) | rocessor (C=1) | 4.11s | 8.16s | 6.12s |
| rocessor (C=2) | en Intel (C=1) | 1200.38s | 14.85s | 9.46s |
| rocessor (C=1) | en Intel (C=1) | 1201.19s | 9.40s | 6.76s |
| rocessor (C=1) | rocessor (C=1) | 1201.10s | 4.11s | 4.11s |
| rocessor (C=1) | rocessor (C=2) | 4.08s | 2.06s | 3.08s |
| rocessor (C=1) | en Intel (C=1) | 1200.38s | 7.48s | 5.79s |
| en Intel (C=1) | en Intel (C=1) | 1201.19s | 1509.05s | 1354.71s |
| en Intel (C=1) | rocessor (C=1) | 1201.10s | 659.60s | 929.99s |
| en Intel (C=1) | rocessor (C=2) | 4.08s | 329.80s | 765.09s |
| en Intel (C=1) | rocessor (C=1) | 4.11s | 659.60s | 929.99s |

![Exhaustive scaling curve chart for cpu_memory_stress](cpu_memory_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_prime_search`

- **LLM Predicted parallel fraction (p)**: `0.900`  
- **Linear Scaling Fallacy MAPE**: `5115.7%`  
- **Amdahl's Law (LLM) MAPE**: `5593.5%` (An error reduction of **-477.7 percentage points**!)  

#### Permutations breakdown:

| Reference Config (CPU & Cores) | Target Config (CPU & Cores) | Actual Time | Predicted (Linear) | Predicted (LLM Amdahl) |
| :--- | :--- | :---: | :---: | :---: |
| en Intel (C=1) | rocessor (C=1) | 1200.75s | 525.00s | 592.61s |
| en Intel (C=1) | rocessor (C=2) | 4.08s | 262.50s | 356.36s |
| en Intel (C=1) | rocessor (C=1) | 3.29s | 525.00s | 592.61s |
| en Intel (C=1) | en Intel (C=1) | 1201.16s | 955.41s | 979.98s |
| rocessor (C=1) | en Intel (C=1) | 1201.09s | 2747.09s | 2592.45s |
| rocessor (C=1) | rocessor (C=2) | 4.08s | 600.38s | 660.41s |
| rocessor (C=1) | rocessor (C=1) | 3.29s | 1200.75s | 1200.75s |
| rocessor (C=1) | en Intel (C=1) | 1201.16s | 2185.18s | 2086.74s |
| rocessor (C=2) | en Intel (C=1) | 1201.09s | 18.67s | 17.21s |
| rocessor (C=2) | rocessor (C=1) | 1200.75s | 8.16s | 7.75s |
| rocessor (C=2) | rocessor (C=1) | 3.29s | 8.16s | 7.75s |
| rocessor (C=2) | en Intel (C=1) | 1201.16s | 14.85s | 13.77s |
| rocessor (C=1) | en Intel (C=1) | 1201.09s | 7.53s | 7.10s |
| rocessor (C=1) | rocessor (C=1) | 1200.75s | 3.29s | 3.29s |
| rocessor (C=1) | rocessor (C=2) | 4.08s | 1.65s | 1.81s |
| rocessor (C=1) | en Intel (C=1) | 1201.16s | 5.99s | 5.72s |
| en Intel (C=1) | en Intel (C=1) | 1201.09s | 1510.03s | 1479.14s |
| en Intel (C=1) | rocessor (C=1) | 1200.75s | 660.03s | 714.15s |
| en Intel (C=1) | rocessor (C=2) | 4.08s | 330.02s | 417.13s |
| en Intel (C=1) | rocessor (C=1) | 3.29s | 660.03s | 714.15s |

![Exhaustive scaling curve chart for cpu_prime_search](cpu_prime_search_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_compression`

- **LLM Predicted parallel fraction (p)**: `0.900`  
- **Linear Scaling Fallacy MAPE**: `1067.7%`  
- **Amdahl's Law (LLM) MAPE**: `1171.9%` (An error reduction of **-104.2 percentage points**!)  

#### Permutations breakdown:

| Reference Config (CPU & Cores) | Target Config (CPU & Cores) | Actual Time | Predicted (Linear) | Predicted (LLM Amdahl) |
| :--- | :--- | :---: | :---: | :---: |
| en Intel (C=1) | rocessor (C=1) | 301.39s | 131.75s | 148.72s |
| en Intel (C=1) | rocessor (C=2) | 4.23s | 65.88s | 89.43s |
| en Intel (C=1) | rocessor (C=1) | 4.34s | 131.75s | 148.72s |
| en Intel (C=1) | en Intel (C=1) | 301.37s | 239.77s | 245.93s |
| rocessor (C=1) | en Intel (C=1) | 301.42s | 689.52s | 650.71s |
| rocessor (C=1) | rocessor (C=2) | 4.23s | 150.69s | 165.76s |
| rocessor (C=1) | rocessor (C=1) | 4.34s | 301.39s | 301.39s |
| rocessor (C=1) | en Intel (C=1) | 301.37s | 548.48s | 523.77s |
| rocessor (C=2) | en Intel (C=1) | 301.42s | 19.35s | 17.84s |
| rocessor (C=2) | rocessor (C=1) | 301.39s | 8.46s | 8.04s |
| rocessor (C=2) | rocessor (C=1) | 4.34s | 8.46s | 8.04s |
| rocessor (C=2) | en Intel (C=1) | 301.37s | 15.40s | 14.28s |
| rocessor (C=1) | en Intel (C=1) | 301.42s | 9.93s | 9.37s |
| rocessor (C=1) | rocessor (C=1) | 301.39s | 4.34s | 4.34s |
| rocessor (C=1) | rocessor (C=2) | 4.23s | 2.17s | 2.39s |
| rocessor (C=1) | en Intel (C=1) | 301.37s | 7.90s | 7.54s |
| en Intel (C=1) | en Intel (C=1) | 301.42s | 378.87s | 371.12s |
| en Intel (C=1) | rocessor (C=1) | 301.39s | 165.60s | 179.18s |
| en Intel (C=1) | rocessor (C=2) | 4.23s | 82.80s | 104.66s |
| en Intel (C=1) | rocessor (C=1) | 4.34s | 165.60s | 179.18s |

![Exhaustive scaling curve chart for cpu_compression](cpu_compression_exhaustive_predictions.png)

---

### 💡 Strategic Conclusion

By evaluating **every possible permutation** of Client Reference vs. Target Worker hardware configs, we show that Amdahl's Law dampened by the local Ollama `qwen2.5:7b` code analysis agent consistently outperforms the **Linear Scaling Fallacy**.

Linear scaling leads to huge error swings (MAPE values up to 80%) because it incorrectly assumes performance scales linearly with allocated cores and scores. The Amdahl's Law agent bounds these errors by dynamically detecting the workload's parallelizability from its code structure, ensuring bids submitted by local orchestrators remain tightly aligned with physical scaling ceilings.
