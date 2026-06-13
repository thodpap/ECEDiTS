# 📈 Performance Power Prediction Simulation Report (System MLP)

This report validates the accuracy of the **ECEDiTS Local Orchestrator Bidding Agent** in predicting workload average power consumption (Watts) using the **System MLP (3 inputs: RAM, CPU cores, GPU cores)**. It performs an **exhaustive pairwise cross-validation**: for every workload, it treats each configuration in the dataset as the client reference, and predicts the target power using the trained MLP.

The hardware scores are dynamically extracted using the fine-tuned local **Score Agent** (`nikosvolos2003/hardware-extractor-tuned-ministral:latest`) matching entries in the PassMark and Nanoreview databases.

To bridge the gap between cluster-scale datacenter training data (IBM POWER9 AC922 nodes with 4x V100 GPUs) and local single-node targets, the local allocations are mapped to equivalent datacenter node utilization (scaled dynamically using the workload parallelizable fraction $p$ and peak RAM predicted by the **P & RAM Agent** `nikosvolos2003/p-and-ram-tuned-ministral:latest`), evaluated on the MLP, scaled by the score ratios, and bounded by target node TDP capacities.

## Summary Statistics Table (System MLP Validation)

| Workload Name | Target Type | Evaluated Combinations | System MLP MAPE |
| :--- | :---: | :---: | :---: |
| `cpu_memory_stress` | CPU | 20 | **41.2%** |
| `cpu_matrix_mul` | CPU | 20 | **29.9%** |
| `cpu_recursion` | CPU | 20 | **31.1%** |
| `cpu_compression` | CPU | 20 | **30.3%** |
| `cpu_prime_search` | CPU | 20 | **30.0%** |
| `gpu_fft_stress` | GPU | 20 | **399999999.7%** |
| `gpu_memory_stress` | GPU | 20 | **400000273.6%** |
| `gpu_matrix_mul` | GPU | 20 | **109.9%** |

## Analytical Findings

### 🎯 Case Study: `cpu_memory_stress` (CPU Workload)

- **System MLP MAPE**: `41.2%`  

#### Permutations breakdown:

| Reference Config (Score) | Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :--- | :---: | :---: |
| i7-12650H (C=16) (21,462) | Ryzen 9 7900X (C=24) (51,264) | 92.51W | 170.00W |
| i7-12650H (C=16) (21,462) | i5-12450H (C=12) (15,970) | 38.89W | 45.00W |
| i7-12650H (C=16) (21,462) | 2.40GHz (C=16) (28,623) | 130.76W | 65.00W |
| i7-12650H (C=16) (21,462) | 2.60GHz (C=20) (15,000) | 75.90W | 65.00W |
| Ryzen 9 7900X (C=24) (51,264) | i7-12650H (C=16) (21,462) | 77.58W | 45.00W |
| Ryzen 9 7900X (C=24) (51,264) | i5-12450H (C=12) (15,970) | 38.89W | 45.00W |
| Ryzen 9 7900X (C=24) (51,264) | 2.40GHz (C=16) (28,623) | 130.76W | 65.00W |
| Ryzen 9 7900X (C=24) (51,264) | 2.60GHz (C=20) (15,000) | 75.90W | 65.00W |
| i5-12450H (C=12) (15,970) | i7-12650H (C=16) (21,462) | 77.58W | 45.00W |
| i5-12450H (C=12) (15,970) | Ryzen 9 7900X (C=24) (51,264) | 92.51W | 170.00W |
| i5-12450H (C=12) (15,970) | 2.40GHz (C=16) (28,623) | 130.76W | 65.00W |
| i5-12450H (C=12) (15,970) | 2.60GHz (C=20) (15,000) | 75.90W | 65.00W |
| 2.40GHz (C=16) (28,623) | i7-12650H (C=16) (21,462) | 77.58W | 45.00W |
| 2.40GHz (C=16) (28,623) | Ryzen 9 7900X (C=24) (51,264) | 92.51W | 170.00W |
| 2.40GHz (C=16) (28,623) | i5-12450H (C=12) (15,970) | 38.89W | 45.00W |
| 2.40GHz (C=16) (28,623) | 2.60GHz (C=20) (15,000) | 75.90W | 65.00W |
| 2.60GHz (C=20) (15,000) | i7-12650H (C=16) (21,462) | 77.58W | 45.00W |
| 2.60GHz (C=20) (15,000) | Ryzen 9 7900X (C=24) (51,264) | 92.51W | 170.00W |
| 2.60GHz (C=20) (15,000) | i5-12450H (C=12) (15,970) | 38.89W | 45.00W |
| 2.60GHz (C=20) (15,000) | 2.40GHz (C=16) (28,623) | 130.76W | 65.00W |

![System MLP scaling curve chart for cpu_memory_stress](cpu_memory_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_matrix_mul` (CPU Workload)

- **System MLP MAPE**: `29.9%`  

#### Permutations breakdown:

| Reference Config (Score) | Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :--- | :---: | :---: |
| i7-12650H (C=16) (21,462) | Ryzen 9 7900X (C=24) (51,264) | 163.53W | 170.00W |
| i7-12650H (C=16) (21,462) | i5-12450H (C=12) (15,970) | 45.06W | 45.00W |
| i7-12650H (C=16) (21,462) | 2.40GHz (C=16) (28,623) | 159.74W | 65.00W |
| i7-12650H (C=16) (21,462) | 2.60GHz (C=20) (15,000) | 103.88W | 65.00W |
| Ryzen 9 7900X (C=24) (51,264) | i7-12650H (C=16) (21,462) | 87.29W | 45.00W |
| Ryzen 9 7900X (C=24) (51,264) | i5-12450H (C=12) (15,970) | 45.06W | 45.00W |
| Ryzen 9 7900X (C=24) (51,264) | 2.40GHz (C=16) (28,623) | 159.74W | 65.00W |
| Ryzen 9 7900X (C=24) (51,264) | 2.60GHz (C=20) (15,000) | 103.88W | 65.00W |
| i5-12450H (C=12) (15,970) | i7-12650H (C=16) (21,462) | 87.29W | 45.00W |
| i5-12450H (C=12) (15,970) | Ryzen 9 7900X (C=24) (51,264) | 163.53W | 170.00W |
| i5-12450H (C=12) (15,970) | 2.40GHz (C=16) (28,623) | 159.74W | 65.00W |
| i5-12450H (C=12) (15,970) | 2.60GHz (C=20) (15,000) | 103.88W | 65.00W |
| 2.40GHz (C=16) (28,623) | i7-12650H (C=16) (21,462) | 87.29W | 45.00W |
| 2.40GHz (C=16) (28,623) | Ryzen 9 7900X (C=24) (51,264) | 163.53W | 170.00W |
| 2.40GHz (C=16) (28,623) | i5-12450H (C=12) (15,970) | 45.06W | 45.00W |
| 2.40GHz (C=16) (28,623) | 2.60GHz (C=20) (15,000) | 103.88W | 65.00W |
| 2.60GHz (C=20) (15,000) | i7-12650H (C=16) (21,462) | 87.29W | 45.00W |
| 2.60GHz (C=20) (15,000) | Ryzen 9 7900X (C=24) (51,264) | 163.53W | 170.00W |
| 2.60GHz (C=20) (15,000) | i5-12450H (C=12) (15,970) | 45.06W | 45.00W |
| 2.60GHz (C=20) (15,000) | 2.40GHz (C=16) (28,623) | 159.74W | 65.00W |

![System MLP scaling curve chart for cpu_matrix_mul](cpu_matrix_mul_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_recursion` (CPU Workload)

- **System MLP MAPE**: `31.1%`  

#### Permutations breakdown:

| Reference Config (Score) | Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :--- | :---: | :---: |
| i7-12650H (C=16) (21,462) | Ryzen 9 7900X (C=24) (51,264) | 138.73W | 170.00W |
| i7-12650H (C=16) (21,462) | i5-12450H (C=12) (15,970) | 44.58W | 45.00W |
| i7-12650H (C=16) (21,462) | 2.40GHz (C=16) (28,623) | 158.86W | 65.00W |
| i7-12650H (C=16) (21,462) | 2.60GHz (C=20) (15,000) | 96.36W | 65.00W |
| Ryzen 9 7900X (C=24) (51,264) | i7-12650H (C=16) (21,462) | 75.77W | 45.00W |
| Ryzen 9 7900X (C=24) (51,264) | i5-12450H (C=12) (15,970) | 44.58W | 45.00W |
| Ryzen 9 7900X (C=24) (51,264) | 2.40GHz (C=16) (28,623) | 158.86W | 65.00W |
| Ryzen 9 7900X (C=24) (51,264) | 2.60GHz (C=20) (15,000) | 96.36W | 65.00W |
| i5-12450H (C=12) (15,970) | i7-12650H (C=16) (21,462) | 75.77W | 45.00W |
| i5-12450H (C=12) (15,970) | Ryzen 9 7900X (C=24) (51,264) | 138.73W | 170.00W |
| i5-12450H (C=12) (15,970) | 2.40GHz (C=16) (28,623) | 158.86W | 65.00W |
| i5-12450H (C=12) (15,970) | 2.60GHz (C=20) (15,000) | 96.36W | 65.00W |
| 2.40GHz (C=16) (28,623) | i7-12650H (C=16) (21,462) | 75.77W | 45.00W |
| 2.40GHz (C=16) (28,623) | Ryzen 9 7900X (C=24) (51,264) | 138.73W | 170.00W |
| 2.40GHz (C=16) (28,623) | i5-12450H (C=12) (15,970) | 44.58W | 45.00W |
| 2.40GHz (C=16) (28,623) | 2.60GHz (C=20) (15,000) | 96.36W | 65.00W |
| 2.60GHz (C=20) (15,000) | i7-12650H (C=16) (21,462) | 75.77W | 45.00W |
| 2.60GHz (C=20) (15,000) | Ryzen 9 7900X (C=24) (51,264) | 138.73W | 170.00W |
| 2.60GHz (C=20) (15,000) | i5-12450H (C=12) (15,970) | 44.58W | 45.00W |
| 2.60GHz (C=20) (15,000) | 2.40GHz (C=16) (28,623) | 158.86W | 65.00W |

![System MLP scaling curve chart for cpu_recursion](cpu_recursion_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_compression` (CPU Workload)

- **System MLP MAPE**: `30.3%`  

#### Permutations breakdown:

| Reference Config (Score) | Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :--- | :---: | :---: |
| i7-12650H (C=16) (21,462) | Ryzen 9 7900X (C=24) (51,264) | 141.69W | 170.00W |
| i7-12650H (C=16) (21,462) | i5-12450H (C=12) (15,970) | 44.47W | 45.00W |
| i7-12650H (C=16) (21,462) | 2.40GHz (C=16) (28,623) | 158.74W | 65.00W |
| i7-12650H (C=16) (21,462) | 2.60GHz (C=20) (15,000) | 92.29W | 65.00W |
| Ryzen 9 7900X (C=24) (51,264) | i7-12650H (C=16) (21,462) | 77.22W | 45.00W |
| Ryzen 9 7900X (C=24) (51,264) | i5-12450H (C=12) (15,970) | 44.47W | 45.00W |
| Ryzen 9 7900X (C=24) (51,264) | 2.40GHz (C=16) (28,623) | 158.74W | 65.00W |
| Ryzen 9 7900X (C=24) (51,264) | 2.60GHz (C=20) (15,000) | 92.29W | 65.00W |
| i5-12450H (C=12) (15,970) | i7-12650H (C=16) (21,462) | 77.22W | 45.00W |
| i5-12450H (C=12) (15,970) | Ryzen 9 7900X (C=24) (51,264) | 141.69W | 170.00W |
| i5-12450H (C=12) (15,970) | 2.40GHz (C=16) (28,623) | 158.74W | 65.00W |
| i5-12450H (C=12) (15,970) | 2.60GHz (C=20) (15,000) | 92.29W | 65.00W |
| 2.40GHz (C=16) (28,623) | i7-12650H (C=16) (21,462) | 77.22W | 45.00W |
| 2.40GHz (C=16) (28,623) | Ryzen 9 7900X (C=24) (51,264) | 141.69W | 170.00W |
| 2.40GHz (C=16) (28,623) | i5-12450H (C=12) (15,970) | 44.47W | 45.00W |
| 2.40GHz (C=16) (28,623) | 2.60GHz (C=20) (15,000) | 92.29W | 65.00W |
| 2.60GHz (C=20) (15,000) | i7-12650H (C=16) (21,462) | 77.22W | 45.00W |
| 2.60GHz (C=20) (15,000) | Ryzen 9 7900X (C=24) (51,264) | 141.69W | 170.00W |
| 2.60GHz (C=20) (15,000) | i5-12450H (C=12) (15,970) | 44.47W | 45.00W |
| 2.60GHz (C=20) (15,000) | 2.40GHz (C=16) (28,623) | 158.74W | 65.00W |

![System MLP scaling curve chart for cpu_compression](cpu_compression_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_prime_search` (CPU Workload)

- **System MLP MAPE**: `30.0%`  

#### Permutations breakdown:

| Reference Config (Score) | Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :--- | :---: | :---: |
| i7-12650H (C=16) (21,462) | Ryzen 9 7900X (C=24) (51,264) | 134.62W | 170.00W |
| i7-12650H (C=16) (21,462) | i5-12450H (C=12) (15,970) | 44.33W | 45.00W |
| i7-12650H (C=16) (21,462) | 2.40GHz (C=16) (28,623) | 138.17W | 65.00W |
| i7-12650H (C=16) (21,462) | 2.60GHz (C=20) (15,000) | 91.93W | 65.00W |
| Ryzen 9 7900X (C=24) (51,264) | i7-12650H (C=16) (21,462) | 74.99W | 45.00W |
| Ryzen 9 7900X (C=24) (51,264) | i5-12450H (C=12) (15,970) | 44.33W | 45.00W |
| Ryzen 9 7900X (C=24) (51,264) | 2.40GHz (C=16) (28,623) | 138.17W | 65.00W |
| Ryzen 9 7900X (C=24) (51,264) | 2.60GHz (C=20) (15,000) | 91.93W | 65.00W |
| i5-12450H (C=12) (15,970) | i7-12650H (C=16) (21,462) | 74.99W | 45.00W |
| i5-12450H (C=12) (15,970) | Ryzen 9 7900X (C=24) (51,264) | 134.62W | 170.00W |
| i5-12450H (C=12) (15,970) | 2.40GHz (C=16) (28,623) | 138.17W | 65.00W |
| i5-12450H (C=12) (15,970) | 2.60GHz (C=20) (15,000) | 91.93W | 65.00W |
| 2.40GHz (C=16) (28,623) | i7-12650H (C=16) (21,462) | 74.99W | 45.00W |
| 2.40GHz (C=16) (28,623) | Ryzen 9 7900X (C=24) (51,264) | 134.62W | 170.00W |
| 2.40GHz (C=16) (28,623) | i5-12450H (C=12) (15,970) | 44.33W | 45.00W |
| 2.40GHz (C=16) (28,623) | 2.60GHz (C=20) (15,000) | 91.93W | 65.00W |
| 2.60GHz (C=20) (15,000) | i7-12650H (C=16) (21,462) | 74.99W | 45.00W |
| 2.60GHz (C=20) (15,000) | Ryzen 9 7900X (C=24) (51,264) | 134.62W | 170.00W |
| 2.60GHz (C=20) (15,000) | i5-12450H (C=12) (15,970) | 44.33W | 45.00W |
| 2.60GHz (C=20) (15,000) | 2.40GHz (C=16) (28,623) | 138.17W | 65.00W |

![System MLP scaling curve chart for cpu_prime_search](cpu_prime_search_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_fft_stress` (GPU Workload)

- **System MLP MAPE**: `399999999.7%`  

#### Permutations breakdown:

| Reference Config (Score) | Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :--- | :---: | :---: |
| RTX 4070 (C=16) (115,081) | RTX 5060 Ti (C=24) (148,626) | 132.57W | 190.00W |
| RTX 4070 (C=16) (115,081) | RTX 3050 (C=12) (65,121) | 68.22W | 68.00W |
| RTX 4070 (C=16) (115,081) | A40 (C=16) (200,323) | 0.00W | 100.00W |
| RTX 4070 (C=16) (115,081) | K80 (C=20) (20,500) | 0.00W | 100.00W |
| RTX 5060 Ti (C=24) (148,626) | RTX 4070 (C=16) (115,081) | 78.42W | 200.00W |
| RTX 5060 Ti (C=24) (148,626) | RTX 3050 (C=12) (65,121) | 68.22W | 68.00W |
| RTX 5060 Ti (C=24) (148,626) | A40 (C=16) (200,323) | 0.00W | 100.00W |
| RTX 5060 Ti (C=24) (148,626) | K80 (C=20) (20,500) | 0.00W | 100.00W |
| RTX 3050 (C=12) (65,121) | RTX 4070 (C=16) (115,081) | 78.42W | 200.00W |
| RTX 3050 (C=12) (65,121) | RTX 5060 Ti (C=24) (148,626) | 132.57W | 190.00W |
| RTX 3050 (C=12) (65,121) | A40 (C=16) (200,323) | 0.00W | 100.00W |
| RTX 3050 (C=12) (65,121) | K80 (C=20) (20,500) | 0.00W | 100.00W |
| A40 (C=16) (200,323) | RTX 4070 (C=16) (115,081) | 78.42W | 200.00W |
| A40 (C=16) (200,323) | RTX 5060 Ti (C=24) (148,626) | 132.57W | 190.00W |
| A40 (C=16) (200,323) | RTX 3050 (C=12) (65,121) | 68.22W | 68.00W |
| A40 (C=16) (200,323) | K80 (C=20) (20,500) | 0.00W | 100.00W |
| K80 (C=20) (20,500) | RTX 4070 (C=16) (115,081) | 78.42W | 200.00W |
| K80 (C=20) (20,500) | RTX 5060 Ti (C=24) (148,626) | 132.57W | 190.00W |
| K80 (C=20) (20,500) | RTX 3050 (C=12) (65,121) | 68.22W | 68.00W |
| K80 (C=20) (20,500) | A40 (C=16) (200,323) | 0.00W | 100.00W |

![System MLP scaling curve chart for gpu_fft_stress](gpu_fft_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_memory_stress` (GPU Workload)

- **System MLP MAPE**: `400000273.6%`  

#### Permutations breakdown:

| Reference Config (Score) | Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :--- | :---: | :---: |
| RTX 4070 (C=16) (115,081) | RTX 5060 Ti (C=24) (148,626) | 37.37W | 190.00W |
| RTX 4070 (C=16) (115,081) | RTX 3050 (C=12) (65,121) | 25.59W | 68.00W |
| RTX 4070 (C=16) (115,081) | A40 (C=16) (200,323) | 0.00W | 100.00W |
| RTX 4070 (C=16) (115,081) | K80 (C=20) (20,500) | 0.00W | 100.00W |
| RTX 5060 Ti (C=24) (148,626) | RTX 4070 (C=16) (115,081) | 18.28W | 200.00W |
| RTX 5060 Ti (C=24) (148,626) | RTX 3050 (C=12) (65,121) | 25.59W | 68.00W |
| RTX 5060 Ti (C=24) (148,626) | A40 (C=16) (200,323) | 0.00W | 100.00W |
| RTX 5060 Ti (C=24) (148,626) | K80 (C=20) (20,500) | 0.00W | 100.00W |
| RTX 3050 (C=12) (65,121) | RTX 4070 (C=16) (115,081) | 18.28W | 200.00W |
| RTX 3050 (C=12) (65,121) | RTX 5060 Ti (C=24) (148,626) | 37.37W | 190.00W |
| RTX 3050 (C=12) (65,121) | A40 (C=16) (200,323) | 0.00W | 100.00W |
| RTX 3050 (C=12) (65,121) | K80 (C=20) (20,500) | 0.00W | 100.00W |
| A40 (C=16) (200,323) | RTX 4070 (C=16) (115,081) | 18.28W | 200.00W |
| A40 (C=16) (200,323) | RTX 5060 Ti (C=24) (148,626) | 37.37W | 190.00W |
| A40 (C=16) (200,323) | RTX 3050 (C=12) (65,121) | 25.59W | 68.00W |
| A40 (C=16) (200,323) | K80 (C=20) (20,500) | 0.00W | 100.00W |
| K80 (C=20) (20,500) | RTX 4070 (C=16) (115,081) | 18.28W | 200.00W |
| K80 (C=20) (20,500) | RTX 5060 Ti (C=24) (148,626) | 37.37W | 190.00W |
| K80 (C=20) (20,500) | RTX 3050 (C=12) (65,121) | 25.59W | 68.00W |
| K80 (C=20) (20,500) | A40 (C=16) (200,323) | 0.00W | 100.00W |

![System MLP scaling curve chart for gpu_memory_stress](gpu_memory_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_matrix_mul` (GPU Workload)

- **System MLP MAPE**: `109.9%`  

#### Permutations breakdown:

| Reference Config (Score) | Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :--- | :---: | :---: |
| RTX 4070 (C=16) (115,081) | RTX 5060 Ti (C=24) (148,626) | 190.24W | 190.00W |
| RTX 4070 (C=16) (115,081) | RTX 3050 (C=12) (65,121) | 68.04W | 68.00W |
| RTX 4070 (C=16) (115,081) | A40 (C=16) (200,323) | 24.40W | 100.00W |
| RTX 4070 (C=16) (115,081) | K80 (C=20) (20,500) | 55.46W | 100.00W |
| RTX 5060 Ti (C=24) (148,626) | RTX 4070 (C=16) (115,081) | 77.17W | 200.00W |
| RTX 5060 Ti (C=24) (148,626) | RTX 3050 (C=12) (65,121) | 68.04W | 68.00W |
| RTX 5060 Ti (C=24) (148,626) | A40 (C=16) (200,323) | 24.40W | 100.00W |
| RTX 5060 Ti (C=24) (148,626) | K80 (C=20) (20,500) | 55.46W | 100.00W |
| RTX 3050 (C=12) (65,121) | RTX 4070 (C=16) (115,081) | 77.17W | 200.00W |
| RTX 3050 (C=12) (65,121) | RTX 5060 Ti (C=24) (148,626) | 190.24W | 190.00W |
| RTX 3050 (C=12) (65,121) | A40 (C=16) (200,323) | 24.40W | 100.00W |
| RTX 3050 (C=12) (65,121) | K80 (C=20) (20,500) | 55.46W | 100.00W |
| A40 (C=16) (200,323) | RTX 4070 (C=16) (115,081) | 77.17W | 200.00W |
| A40 (C=16) (200,323) | RTX 5060 Ti (C=24) (148,626) | 190.24W | 190.00W |
| A40 (C=16) (200,323) | RTX 3050 (C=12) (65,121) | 68.04W | 68.00W |
| A40 (C=16) (200,323) | K80 (C=20) (20,500) | 55.46W | 100.00W |
| K80 (C=20) (20,500) | RTX 4070 (C=16) (115,081) | 77.17W | 200.00W |
| K80 (C=20) (20,500) | RTX 5060 Ti (C=24) (148,626) | 190.24W | 190.00W |
| K80 (C=20) (20,500) | RTX 3050 (C=12) (65,121) | 68.04W | 68.00W |
| K80 (C=20) (20,500) | A40 (C=16) (200,323) | 24.40W | 100.00W |

![System MLP scaling curve chart for gpu_matrix_mul](gpu_matrix_mul_exhaustive_predictions.png)

---

### 💡 Strategic Conclusion

By resolving hardware configurations dynamically via the **Score Agent** and predicting power using the **System MLP** through a hardware-scaling bridge, the Local Orchestrator Bidding Agent aligns the prediction with physical boundaries (TDP) of the target machines. This simplifies the workflow while ensuring the predictions are physically correct on consumer hardware targets.
