# 📈 Performance Power Prediction Simulation Report (Final With Capping)

This report validates the accuracy of the **ECEDiTS Local Orchestrator Bidding Agent**. It explicitly compares the Raw ML predictions (which suffer from Datacenter scale skewness) vs the Final System output (which is bounded by the target node TDP capacities).

## Summary Statistics Table

| Workload Name | Target Type | Targets | Uncapped MAPE | Capped MAPE | Capped WMAPE |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `cpu_memory_stress` | CPU | 5 | 432.5% | **37.8%** | **43.4%** |
| `cpu_matrix_mul` | CPU | 5 | 324.6% | **39.2%** | **42.8%** |
| `cpu_recursion` | CPU | 5 | 364.3% | **35.5%** | **40.8%** |
| `cpu_compression` | CPU | 5 | 361.2% | **34.7%** | **39.1%** |
| `cpu_prime_search` | CPU | 5 | 380.9% | **34.5%** | **38.8%** |
| `gpu_fft_stress` | GPU | 3 | 103.0% | **32.9%** | **27.4%** |
| `gpu_memory_stress` | GPU | 3 | 12.5% | **12.5%** | **9.7%** |
| `gpu_matrix_mul` | GPU | 5 | 125.9% | **41.1%** | **38.9%** |
| **AVERAGE** | - | - | **263.1%** | **33.5%** | **35.1%** |


## Analytical Findings

### 🎯 Case Study: `cpu_memory_stress` (CPU Workload)

- **Raw ML Uncapped MAPE**: `432.5%`  
- **System Capped MAPE**: `37.8%`  
- **System Capped WMAPE**: `43.4%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted Uncapped | Predicted Capped |
| :--- | :---: | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 79.95W | 255.19W | **45.00W** |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (48,044) | 130.47W | 995.05W | **170.00W** |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 42.26W | 255.19W | **45.00W** |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 155.29W | 790.19W | **65.00W** |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (13,014) | 131.36W | 614.59W | **65.00W** |

![System LGBM scaling curve chart for cpu_memory_stress](cpu_memory_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_matrix_mul` (CPU Workload)

- **Raw ML Uncapped MAPE**: `324.6%`  
- **System Capped MAPE**: `39.2%`  
- **System Capped WMAPE**: `42.8%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted Uncapped | Predicted Capped |
| :--- | :---: | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 89.99W | 255.19W | **45.00W** |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (48,044) | 199.88W | 995.05W | **170.00W** |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 48.48W | 255.19W | **45.00W** |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 184.08W | 790.19W | **65.00W** |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (13,014) | 159.28W | 614.59W | **65.00W** |

![System LGBM scaling curve chart for cpu_matrix_mul](cpu_matrix_mul_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_recursion` (CPU Workload)

- **Raw ML Uncapped MAPE**: `364.3%`  
- **System Capped MAPE**: `35.5%`  
- **System Capped WMAPE**: `40.8%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted Uncapped | Predicted Capped |
| :--- | :---: | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 78.25W | 255.19W | **45.00W** |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (48,044) | 158.50W | 995.05W | **170.00W** |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 47.98W | 255.19W | **45.00W** |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 183.34W | 790.19W | **65.00W** |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (13,014) | 151.80W | 614.59W | **65.00W** |

![System LGBM scaling curve chart for cpu_recursion](cpu_recursion_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_compression` (CPU Workload)

- **Raw ML Uncapped MAPE**: `361.2%`  
- **System Capped MAPE**: `34.7%`  
- **System Capped WMAPE**: `39.1%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted Uncapped | Predicted Capped |
| :--- | :---: | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 79.68W | 255.19W | **45.00W** |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (48,044) | 164.56W | 995.05W | **170.00W** |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 47.87W | 255.19W | **45.00W** |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 183.02W | 790.19W | **65.00W** |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (13,014) | 147.74W | 614.59W | **65.00W** |

![System LGBM scaling curve chart for cpu_compression](cpu_compression_exhaustive_predictions.png)

---

### 🎯 Case Study: `cpu_prime_search` (CPU Workload)

- **Raw ML Uncapped MAPE**: `380.9%`  
- **System Capped MAPE**: `34.5%`  
- **System Capped WMAPE**: `38.8%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted Uncapped | Predicted Capped |
| :--- | :---: | :---: | :---: |
| 12th Gen Intel(R) Core(TM) i7-12650H (C=16) (21,462) | 77.47W | 255.19W | **45.00W** |
| AMD Ryzen 9 7900X 12-Core Processor (C=24) (48,044) | 156.06W | 995.05W | **170.00W** |
| 12th Gen Intel(R) Core(TM) i5-12450H (C=12) (15,970) | 47.70W | 255.19W | **45.00W** |
| Intel(R) Xeon(R) Silver 4314 CPU @ 2.40GHz (C=16) (28,623) | 162.74W | 790.19W | **65.00W** |
| Intel(R) Xeon(R) CPU E5-2660 v3 @ 2.60GHz (C=20) (13,014) | 147.38W | 614.59W | **65.00W** |

![System LGBM scaling curve chart for cpu_prime_search](cpu_prime_search_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_fft_stress` (GPU Workload)

- **Raw ML Uncapped MAPE**: `103.0%`  
- **System Capped MAPE**: `32.9%`  
- **System Capped WMAPE**: `27.4%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted Uncapped | Predicted Capped |
| :--- | :---: | :---: | :---: |
| NVIDIA GeForce RTX 4070 Laptop GPU (C=16) (115,081) | 116.35W | 244.77W | **200.00W** |
| NVIDIA GeForce RTX 5060 Ti (C=24) (148,626) | 193.87W | 444.41W | **190.00W** |
| NVIDIA GeForce RTX 3050 Laptop GPU (C=12) (65,121) | 90.29W | 152.98W | **68.00W** |

![System LGBM scaling curve chart for gpu_fft_stress](gpu_fft_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_memory_stress` (GPU Workload)

- **Raw ML Uncapped MAPE**: `12.5%`  
- **System Capped MAPE**: `12.5%`  
- **System Capped WMAPE**: `9.7%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted Uncapped | Predicted Capped |
| :--- | :---: | :---: | :---: |
| NVIDIA GeForce RTX 4070 Laptop GPU (C=16) (115,081) | 52.70W | 58.55W | **58.55W** |
| NVIDIA GeForce RTX 5060 Ti (C=24) (148,626) | 102.96W | 100.88W | **100.88W** |
| NVIDIA GeForce RTX 3050 Laptop GPU (C=12) (65,121) | 48.87W | 37.00W | **37.00W** |

![System LGBM scaling curve chart for gpu_memory_stress](gpu_memory_stress_exhaustive_predictions.png)

---

### 🎯 Case Study: `gpu_matrix_mul` (GPU Workload)

- **Raw ML Uncapped MAPE**: `125.9%`  
- **System Capped MAPE**: `41.1%`  
- **System Capped WMAPE**: `38.9%`  

#### Hardware Targets Breakdown:

| Target Config (Score) | Actual Watts | Predicted Uncapped | Predicted Capped |
| :--- | :---: | :---: | :---: |
| NVIDIA GeForce RTX 4070 Laptop GPU (C=16) (115,081) | 115.07W | 244.77W | **200.00W** |
| NVIDIA GeForce RTX 5060 Ti (C=24) (148,626) | 247.41W | 444.41W | **190.00W** |
| NVIDIA GeForce RTX 3050 Laptop GPU (C=12) (65,121) | 90.35W | 152.98W | **68.00W** |
| NVIDIA A40 (C=16) (200,323) | 185.36W | 666.62W | **100.00W** |
| Tesla K80 (C=20) (20,500) | 160.17W | 333.31W | **100.00W** |

![System LGBM scaling curve chart for gpu_matrix_mul](gpu_matrix_mul_exhaustive_predictions.png)

---

