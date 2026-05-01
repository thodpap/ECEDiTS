import time
import subprocess
import os


def detect_gpu_name() -> str:
    try:
        out = subprocess.check_output(
            ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        name = out.strip().splitlines()[0].strip()
        return name or "Unknown-GPU"
    except Exception:
        return "Unknown-GPU"


def gpu_snapshot() -> str:
    try:
        out = subprocess.check_output(
            [
                "nvidia-smi",
                "--query-gpu=utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
                "--format=csv,noheader,nounits",
            ],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
        util, mem_used, mem_total, temp, power = [x.strip() for x in out.split(",")][:5]
        return (
            f"gpu={util}% vram={mem_used}/{mem_total}MB "
            f"temp={temp}C pwr={power}W"
        )
    except Exception:
        return "gpu=unknown"


def _allocate_with_fallback(cp, requested_size: int):
    size = max(1024, requested_size)
    while size >= 1024:
        try:
            a = cp.random.randn(size, size, dtype=cp.float32)
            b = cp.random.randn(size, size, dtype=cp.float32)
            c = cp.zeros((size, size), dtype=cp.float32)
            cp.cuda.Stream.null.synchronize()
            return size, a, b, c
        except Exception:
            size //= 2
    raise RuntimeError("Could not allocate GPU tensors even at reduced sizes")


def main() -> None:
    print("GPU workload: start", flush=True)

    gpu_name = detect_gpu_name()
    print(f"GPU detected: {gpu_name}", flush=True)

    try:
        import cupy as cp
    except Exception as exc:
        print(f"CuPy not available: {exc}", flush=True)
        raise SystemExit(1)

    requested_size = int(os.getenv("GPU_WORKLOAD_MATRIX_SIZE", "6144"))
    target_seconds = float(os.getenv("GPU_WORKLOAD_SECONDS", "30"))
    warmup_iters = int(os.getenv("GPU_WARMUP_ITERS", "4"))
    block_iters = int(os.getenv("GPU_BLOCK_ITERS", "8"))

    print(
        f"GPU workload config: matrix={requested_size} target={target_seconds:.0f}s "
        f"warmup={warmup_iters} block_iters={block_iters}",
        flush=True,
    )

    try:
        # Force CUDA runtime init to fail fast if GPU runtime is broken.
        cp.cuda.runtime.getDeviceCount()

        # Ensure we run on GPU device 0 explicitly.
        cp.cuda.Device(0).use()

        size, a, b, c = _allocate_with_fallback(cp, requested_size)
        print(f"GPU tensors allocated with matrix size {size}x{size}", flush=True)

        # Warm up CUDA kernels so timing/utilization reflects steady state.
        for _ in range(warmup_iters):
            c = a @ b
        cp.cuda.Stream.null.synchronize()

        print(f"Warmup done: {gpu_snapshot()}", flush=True)

        total_ops = 0
        started_at = time.time()
        block_id = 0

        while True:
            block_id += 1
            block_start = time.time()
            for _ in range(block_iters):
                c = a @ b
                total_ops += 1
            cp.cuda.Stream.null.synchronize()
            block_elapsed = time.time() - block_start
            total_elapsed = time.time() - started_at

            # Approximate FLOPs for GEMM: 2 * N^3 operations per matmul.
            gflops = 0.0
            if block_elapsed > 0:
                gflops = (2.0 * (size ** 3) * block_iters) / block_elapsed / 1e9

            print(
                f"GPU block {block_id}: matmuls={total_ops} "
                f"block_time={block_elapsed:.2f}s total_time={total_elapsed:.2f}s "
                f"throughput={gflops:.1f} GFLOP/s {gpu_snapshot()}",
                flush=True,
            )

            if total_elapsed >= target_seconds:
                elapsed = total_elapsed
                break
    except Exception as exc:
        msg = str(exc)
        if "no kernel image is available for execution on the device" in msg:
            print(
                "GPU workload failed: CUDA build does not support this GPU architecture.",
                flush=True,
            )
            print("Rebuild image with newer CUDA/CuPy wheels.", flush=True)
            raise SystemExit(1)
        raise

    # Pull scalar to host for a deterministic completion check.
    checksum = float(cp.linalg.norm(c).item())
    print(
        f"GPU workload: ok ({total_ops} matmuls, {elapsed:.2f}s, norm={checksum:.3f})",
        flush=True,
    )


if __name__ == "__main__":
    main()
