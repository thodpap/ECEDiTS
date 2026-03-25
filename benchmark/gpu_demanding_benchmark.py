#!/usr/bin/env python3
"""GPU demanding benchmark that reports total completion time.

The workload is repeated dense matrix multiplication on CUDA.
"""

from __future__ import annotations

import argparse
import time

import torch


DTYPE_MAP = {
    "float16": torch.float16,
    "float32": torch.float32,
    "bfloat16": torch.bfloat16,
}


def run_gpu_benchmark(
    size: int,
    iterations: int,
    warmup: int,
    dtype: torch.dtype,
    seed: int | None,
) -> tuple[float, float]:
    if seed is not None:
        torch.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)

    device = torch.device("cuda")
    a = torch.randn((size, size), device=device, dtype=dtype)
    b = torch.randn((size, size), device=device, dtype=dtype)

    for _ in range(warmup):
        _ = a @ b
    torch.cuda.synchronize()

    start = time.perf_counter()
    checksum = 0.0
    for _ in range(iterations):
        c = a @ b
        checksum += float(c[0, 0].item())
    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start

    _ = checksum
    return elapsed, elapsed / iterations


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="GPU completion-time benchmark")
    parser.add_argument("--size", type=int, default=3072, help="Square matrix size")
    parser.add_argument("--iterations", type=int, default=30000, help="Number of multiplications")
    parser.add_argument("--warmup", type=int, default=10, help="Warmup iterations")
    parser.add_argument(
        "--dtype",
        choices=sorted(DTYPE_MAP.keys()),
        default="float16",
        help="Tensor dtype",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed (set -1 to disable)")
    return parser.parse_args()


def main() -> None:
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is not available. Install a CUDA-enabled PyTorch build and try again.")

    args = parse_args()
    seed = None if args.seed == -1 else args.seed

    elapsed, per_iter = run_gpu_benchmark(
        size=args.size,
        iterations=args.iterations,
        warmup=args.warmup,
        dtype=DTYPE_MAP[args.dtype],
        seed=seed,
    )

    gpu_name = torch.cuda.get_device_name(0)
    print("GPU demanding benchmark finished")
    print(f"gpu={gpu_name}")
    print(
        f"matrix_size={args.size} iterations={args.iterations} "
        f"warmup={args.warmup} dtype={args.dtype}"
    )
    print(f"total_elapsed_seconds={elapsed:.6f}")
    print(f"average_seconds_per_iteration={per_iter:.6f}")


if __name__ == "__main__":
    main()
