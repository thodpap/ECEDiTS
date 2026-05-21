# ECEDiTS Benchmark Extractors

This suite is a high-fidelity hardware profiling system used to capture telemetry data (power, RAM, execution time, and temperature) while running stress tests. It isolates CPU and GPU benchmarks to gather accurate signatures for ECEDiTS energy-aware modeling.

## 📋 Requirements
- **OS**: Linux (recommended) or macOS.
- **Python**: Python 3.7+
- **Privileges**: On Linux, `sudo` access is needed to read RAPL power/energy counters.

## 🚀 Setup & Execution

### 1. Fix Permissions (Crucial for Power Data)
To allow the monitor to read CPU power counters (Intel/AMD RAPL) without running the entire suite as root, run the permission fixer from the project root:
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
This will execute all benchmarks, enforce hardware isolation (hiding GPU for CPU tests), and automatically consolidate the results into `results/all_benchmarks.csv`.
```bash
./run_all.py
```

## 📂 Output Structure
- **Raw Data**: `results/raw/<CPU_Model>__<GPU_Model>/<benchmark>_<timestamp>.csv`
- **Metadata**: `results/raw/<CPU_Model>__<GPU_Model>/<benchmark>_results.json`
- **Consolidated Table**: `results/all_benchmarks.csv`

