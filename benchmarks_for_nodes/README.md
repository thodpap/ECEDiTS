# Benchmark

This is a folder with benchmarking programs in python to test out if the score list in cpu and gpu is good for matching times with different hardwares

## Added demanding benchmarks

Two standalone scripts are included to measure time-to-completion:

- `cpu_demanding_benchmark.py`: CPU-only dense matrix multiplication benchmark (NumPy).
- `gpu_demanding_benchmark.py`: GPU dense matrix multiplication benchmark (PyTorch CUDA).

## Run

CPU benchmark:

```bash
python benchmark/cpu_demanding_benchmark.py
```

GPU benchmark:

```bash
python benchmark/gpu_demanding_benchmark.py
```

Both scripts print total elapsed time in seconds and average time per iteration.

## Optional arguments

CPU:

```bash
python benchmark/cpu_demanding_benchmark.py --size 2200 --iterations 400 --seed 42
```

GPU:

```bash
python benchmark/gpu_demanding_benchmark.py --size 4096 --iterations 400 --warmup 15 --dtype float16 --seed 42
```

## Requirements

- CPU benchmark: `numpy`
- GPU benchmark: `torch` with CUDA support