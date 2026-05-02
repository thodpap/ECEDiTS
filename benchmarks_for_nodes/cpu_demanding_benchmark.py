#!/usr/bin/env python3
"""CPU demanding benchmark that reports total completion time.

The workload is repeated dense matrix multiplication on CPU.
"""

from __future__ import annotations

import argparse
import time

import numpy as np


def run_cpu_benchmark(size: int, iterations: int, seed: int | None) -> tuple[float, float]:
    if seed is not None:
        np.random.seed(seed)

    a = np.random.rand(size, size).astype(np.float64)
    b = np.random.rand(size, size).astype(np.float64)

    start = time.perf_counter()
    accumulator = 0.0
    for _ in range(iterations):
        c = a @ b
        accumulator += float(c[0, 0])
    elapsed = time.perf_counter() - start

    # Prevents accidental dead-code elimination assumptions in optimized runtimes.
    _ = accumulator
    return elapsed, elapsed / iterations


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="CPU completion-time benchmark")
    parser.add_argument("--size", type=int, default=1800, help="Square matrix size")
    parser.add_argument("--iterations", type=int, default=4000, help="Number of multiplications")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (set -1 to disable)")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    seed = None if args.seed == -1 else args.seed

    elapsed, per_iter = run_cpu_benchmark(args.size, args.iterations, seed)
    print("CPU demanding benchmark finished")
    print(f"matrix_size={args.size} iterations={args.iterations}")
    print(f"total_elapsed_seconds={elapsed:.6f}")
    print(f"average_seconds_per_iteration={per_iter:.6f}")


if __name__ == "__main__":
    main()
