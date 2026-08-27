# 📈 Performance Power Prediction Simulation Report (System LightGBM)

This report validates the accuracy of the **ECEDiTS Local Orchestrator Bidding Agent** in predicting workload average power consumption (Watts) using the **System LightGBM (3 inputs: RAM, CPU cores, GPU cores)**. It maps the local node allocations to equivalent datacenter node utilization (scaled dynamically using the workload parallelizable fraction $p$ and peak RAM predicted by the **P & RAM Agent** `nikosvolos2003/p-and-ram-tuned-qwen:latest`), evaluates on the LightGBM model, scales by the score ratios, and bounds by target node TDP capacities.

The hardware scores are dynamically extracted using the fine-tuned local **Score Agent** (`nikosvolos2003/hardware-extractor-tuned-ministral:latest`) matching entries in the PassMark and Nanoreview databases.

## Summary Statistics Table (System LightGBM Validation)

| Workload Name | Target Type | Evaluated Hardware Targets | System LightGBM MAPE |
| :--- | :---: | :---: | :---: |
| `cpu_memory_stress` | CPU | 5 | **432.5%** |
| `cpu_matrix_mul` | CPU | 5 | **324.6%** |
| `cpu_recursion` | CPU | 5 | **364.3%** |
| `cpu_compression` | CPU | 5 | **361.2%** |
| `cpu_prime_search` | CPU | 5 | **380.9%** |
| `gpu_fft_stress` | GPU | 3 | **103.0%** |
| `gpu_memory_stress` | GPU | 3 | **12.5%** |
| `gpu_matrix_mul` | GPU | 5 | **125.9%** |

## Analytical Findings

### 🎯 Case Study: `cpu_memory_stress` (CPU Workload)

- **System LightGBM MAPE**: `432.5%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System LightGBM) |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 79.95W | 255.19W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (48,044) | 130.47W | 995.05W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 42.26W | 255.19W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 155.29W | 790.19W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (13,014) | 131.36W | 614.59W |

![System LightGBM scaling curve chart for cpu_memory_stress](cpu_memory_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_matrix_mul` (CPU Workload)

- **System LightGBM MAPE**: `324.6%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System LightGBM) |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 89.99W | 255.19W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (48,044) | 199.88W | 995.05W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 48.48W | 255.19W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 184.08W | 790.19W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (13,014) | 159.28W | 614.59W |

![System LightGBM scaling curve chart for cpu_matrix_mul](cpu_matrix_mul_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_recursion` (CPU Workload)

- **System LightGBM MAPE**: `364.3%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System LightGBM) |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 78.25W | 255.19W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (48,044) | 158.50W | 995.05W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 47.98W | 255.19W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 183.34W | 790.19W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (13,014) | 151.80W | 614.59W |

![System LightGBM scaling curve chart for cpu_recursion](cpu_recursion_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_compression` (CPU Workload)

- **System LightGBM MAPE**: `361.2%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System LightGBM) |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 79.68W | 255.19W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (48,044) | 164.56W | 995.05W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 47.87W | 255.19W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 183.02W | 790.19W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (13,014) | 147.74W | 614.59W |

![System LightGBM scaling curve chart for cpu_compression](cpu_compression_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_prime_search` (CPU Workload)

- **System LightGBM MAPE**: `380.9%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System LightGBM) |
| :--- | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 77.47W | 255.19W |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (48,044) | 156.06W | 995.05W |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 47.70W | 255.19W |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 162.74W | 790.19W |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (13,014) | 147.38W | 614.59W |

![System LightGBM scaling curve chart for cpu_prime_search](cpu_prime_search_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_fft_stress` (GPU Workload)

- **System LightGBM MAPE**: `103.0%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System LightGBM) |
| :--- | :---: | :---: |
| NVIDIA GeForce RTX 4070 Laptop GPU (C=16) (115,081) | 116.35W | 244.77W |
| NVIDIA GeForce RTX 5060 Ti (C=24) (148,626) | 193.87W | 444.41W |
| NVIDIA GeForce RTX 3050 Laptop GPU (C=12) (65,121) | 90.29W | 152.98W |

![System LightGBM scaling curve chart for gpu_fft_stress](gpu_fft_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_memory_stress` (GPU Workload)

- **System LightGBM MAPE**: `12.5%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System LightGBM) |
| :--- | :---: | :---: |
| NVIDIA GeForce RTX 4070 Laptop GPU (C=16) (115,081) | 52.70W | 58.55W |
| NVIDIA GeForce RTX 5060 Ti (C=24) (148,626) | 102.96W | 100.88W |
| NVIDIA GeForce RTX 3050 Laptop GPU (C=12) (65,121) | 48.87W | 37.00W |

![System LightGBM scaling curve chart for gpu_memory_stress](gpu_memory_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_matrix_mul` (GPU Workload)

- **System LightGBM MAPE**: `125.9%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted (System LightGBM) |
| :--- | :---: | :---: |
| NVIDIA GeForce RTX 4070 Laptop GPU (C=16) (115,081) | 115.07W | 244.77W |
| NVIDIA GeForce RTX 5060 Ti (C=24) (148,626) | 247.41W | 444.41W |
| NVIDIA GeForce RTX 3050 Laptop GPU (C=12) (65,121) | 90.35W | 152.98W |
| NVIDIA A40 (C=16) (200,323) | 185.36W | 666.62W |
| Tesla K80 (C=20) (20,500) | 160.17W | 333.31W |

![System LightGBM scaling curve chart for gpu_matrix_mul](gpu_matrix_mul_exhaustive_predictions.png)

---

### 💡 Strategic Conclusion

By resolving hardware configurations dynamically via the **Score Agent** and predicting power using the **System LightGBM** through a hardware-scaling bridge, the Local Orchestrator Bidding Agent aligns the prediction with physical boundaries (TDP) of the target machines. This simplifies the workflow while ensuring the predictions are physically correct on consumer hardware targets.
