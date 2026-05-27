# ECEDiTS Benchmark Extractors

This suite is a high-fidelity hardware profiling system used to capture telemetry data (power, RAM, execution time, and temperature) while running stress tests. It isolates CPU and GPU benchmarks to gather accurate signatures for ECEDiTS energy-aware modeling.

## 🚀 Quick Start (Just Play)
If you are on a new machine and want to run everything automatically (including permissions and environment setup), simply run:
```bash
./play.sh
```

## 🔬 Technical Details

### Hardware Isolation
To ensure clean energy signatures, the suite enforces strict isolation:
- **CPU Benchmarks**: The GPU is hidden via `CUDA_VISIBLE_DEVICES=""`. The monitor logic hardcodes GPU power to `0.0W` to prevent background noise from polluting the CPU signature.
- **GPU Benchmarks**: CPU power consumption is hardcoded to `0.0W` in the reporting, focusing the telemetry entirely on the GPU's impact.

### Telemetry Sampling
The `monitor.py` engine samples at high frequency (approx. 10Hz) to capture:
- **Power**: RAPL (Intel/AMD) for CPU and `nvidia-smi` for NVIDIA GPUs.
- **Thermal**: Package temperatures for CPU and Core temperatures for GPU.
- **Memory**: Peak Resident Set Size (RSS) in MB for the benchmark process and its children.

## 📊 Result Interpretation

Outputs are stored in `results/raw/` and consolidated into `all_benchmarks.csv`.

### CSV Column Reference
| Column | Description |
| :--- | :--- |
| `benchmark_name` | Name of the benchmark (e.g., matrix_mul, gpu_fft). |
| `cpu_model` | The specific CPU model name identified. |
| `gpu_model` | The specific GPU model name identified. |
| `time_taken_s` | Total execution time in seconds. |
| `average_watts` | Mean power draw (Filtered to the target component: CPU+GPU). |
| `average_cpu_temp`| Average CPU temperature during the run (°C). |
| `average_gpu_temp`| Average GPU temperature during the run (°C). |
| `peak_ram_mb` | The maximum memory used by the process (RSS) in MB. |
| `watts_history` | Semicolon-delimited list of filtered power samples (CPU+GPU). |
| `cpu_temp_history`| Semicolon-delimited list of CPU thermal samples. |
| `gpu_temp_history`| Semicolon-delimited list of GPU thermal samples. |
| `average_raw_cpu_watts`| Mean unfiltered CPU power draw (RAPL). |
| `average_raw_gpu_watts`| Mean unfiltered GPU power draw (NVIDIA). |
| `average_system_watts`| Mean total system power (Battery discharge - Laptops only). |
| `raw_cpu_history` | Semicolon-delimited unfiltered CPU power samples. |
| `raw_gpu_history` | Semicolon-delimited unfiltered GPU power samples. |
| `system_watts_history`| Semicolon-delimited total system power samples. |

> **Note**: History columns are designed for ECEDiTS time-series analysis and model training.

## 📋 Requirements
- **OS**: Linux (recommended) or macOS.
- **Python**: Python 3.7+
- **Privileges**: `sudo` access is required once to set hardware counter permissions.

## 🛠 Manual Setup (Optional)

### 1. Fix Permissions
To allow reading RAPL power counters without root:
```bash
cd ..
./fix_permissions.sh
cd benchmarks_extractors
```

### 2. Install Dependencies
```bash
./setup_benchmarks.sh
```

### 3. Run the Suite
```bash
./run_all.py
```

