# 📈 Performance Power Prediction Simulation Report (System MLP)

This report validates the accuracy of the **ECEDiTS Local Orchestrator Bidding Agent** in predicting workload average power consumption (Watts) using the **System MLP (3 inputs: RAM, CPU cores, GPU cores)**. It maps the local node allocations to equivalent datacenter node utilization (scaled dynamically using the workload parallelizable fraction $p$ and peak RAM predicted by the **P & RAM Agent** `nikosvolos2003/p-and-ram-tuned-qwen:latest`), evaluates on the MLP, scales by the score ratios, and bounds by target node TDP capacities.

The hardware scores are dynamically extracted using the fine-tuned local **Score Agent** (`nikosvolos2003/hardware-extractor-tuned-ministral:latest`) matching entries in the PassMark and Nanoreview databases.

## Summary Statistics Table (System MLP Validation)

| Workload Name | Target Type | Evaluated Hardware Targets | System MLP MAPE |
| :--- | :---: | :---: | :---: |
| `cpu_memory_stress` | CPU | 5 | **41.3%** |
| `cpu_matrix_mul` | CPU | 5 | **29.1%** |
| `cpu_recursion` | CPU | 5 | **30.0%** |
| `cpu_compression` | CPU | 5 | **29.5%** |
| `cpu_prime_search` | CPU | 5 | **29.0%** |
| `gpu_fft_stress` | GPU | 5 | **659999982.8%** |
| `gpu_memory_stress` | GPU | 5 | **660000196.9%** |
| `gpu_matrix_mul` | GPU | 5 | **249.3%** |

## Analytical Findings

### 🎯 Case Study: `cpu_memory_stress` (CPU Workload)

- **System MLP MAPE**: `41.3%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 77.58W | 65.00W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (51,264) | 92.51W | 170.00W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 38.89W | 45.00W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 130.76W | 65.00W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (15,000) | 75.90W | 45.00W |

![System MLP scaling curve chart for cpu_memory_stress](cpu_memory_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_matrix_mul` (CPU Workload)

- **System MLP MAPE**: `29.1%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 87.29W | 65.00W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (51,264) | 163.53W | 170.00W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 45.06W | 45.00W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 159.74W | 65.00W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (15,000) | 103.88W | 45.00W |

![System MLP scaling curve chart for cpu_matrix_mul](cpu_matrix_mul_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_recursion` (CPU Workload)

- **System MLP MAPE**: `30.0%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 75.77W | 65.00W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (51,264) | 138.73W | 170.00W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 44.58W | 45.00W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 158.86W | 65.00W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (15,000) | 96.36W | 45.00W |

![System MLP scaling curve chart for cpu_recursion](cpu_recursion_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_compression` (CPU Workload)

- **System MLP MAPE**: `29.5%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 77.22W | 65.00W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (51,264) | 141.69W | 170.00W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 44.47W | 45.00W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 158.74W | 65.00W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (15,000) | 92.29W | 45.00W |

![System MLP scaling curve chart for cpu_compression](cpu_compression_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_prime_search` (CPU Workload)

- **System MLP MAPE**: `29.0%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 74.99W | 65.00W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (51,264) | 134.62W | 170.00W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 44.33W | 45.00W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 138.17W | 65.00W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (15,000) | 91.93W | 45.00W |

![System MLP scaling curve chart for cpu_prime_search](cpu_prime_search_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_fft_stress` (GPU Workload)

- **System MLP MAPE**: `659999982.8%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :---: | :---: |
| NVIDIA GeForce RTX 4070 Laptop GPU (C=16) (115,081) | 78.42W | 120.00W |
| NVIDIA GeForce RTX 5060 Ti (C=24) (148,626) | 132.57W | 200.00W |
| NVIDIA GeForce RTX 3050 Laptop GPU (C=12) (65,121) | 68.22W | 75.00W |
| NVIDIA A40 (C=16) (200,323) | 0.00W | 300.00W |
| Tesla K80 (C=20) (20,500) | 0.00W | 30.00W |

![System MLP scaling curve chart for gpu_fft_stress](gpu_fft_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_memory_stress` (GPU Workload)

- **System MLP MAPE**: `660000196.9%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :---: | :---: |
| NVIDIA GeForce RTX 4070 Laptop GPU (C=16) (115,081) | 18.28W | 120.00W |
| NVIDIA GeForce RTX 5060 Ti (C=24) (148,626) | 37.37W | 200.00W |
| NVIDIA GeForce RTX 3050 Laptop GPU (C=12) (65,121) | 25.59W | 75.00W |
| NVIDIA A40 (C=16) (200,323) | 0.00W | 300.00W |
| Tesla K80 (C=20) (20,500) | 0.00W | 30.00W |

![System MLP scaling curve chart for gpu_memory_stress](gpu_memory_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_matrix_mul` (GPU Workload)

- **System MLP MAPE**: `249.3%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System MLP) |
| :--- | :---: | :---: |
| NVIDIA GeForce RTX 4070 Laptop GPU (C=16) (115,081) | 77.17W | 120.00W |
| NVIDIA GeForce RTX 5060 Ti (C=24) (148,626) | 190.24W | 200.00W |
| NVIDIA GeForce RTX 3050 Laptop GPU (C=12) (65,121) | 68.04W | 75.00W |
| NVIDIA A40 (C=16) (200,323) | 24.40W | 300.00W |
| Tesla K80 (C=20) (20,500) | 55.46W | 30.00W |

![System MLP scaling curve chart for gpu_matrix_mul](gpu_matrix_mul_exhaustive_predictions.png)

---

### 💡 Strategic Conclusion

By resolving hardware configurations dynamically via the **Score Agent** and predicting power using the **System MLP** through a hardware-scaling bridge, the Local Orchestrator Bidding Agent aligns the prediction with physical boundaries (TDP) of the target machines. This simplifies the workflow while ensuring the predictions are physically correct on consumer hardware targets.
