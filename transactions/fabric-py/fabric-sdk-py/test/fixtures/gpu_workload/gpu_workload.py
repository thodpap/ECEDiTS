import time
import subprocess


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


def main() -> None:
    print("GPU workload: start", flush=True)

    gpu_name = detect_gpu_name()
    print(f"GPU detected: {gpu_name}", flush=True)

    try:
        import cupy as cp
    except Exception as exc:
        print(f"CuPy not available: {exc}", flush=True)
        raise SystemExit(1)

    size = 1024
    iterations = 20

    try:
        # Force CUDA runtime init to fail fast if GPU runtime is broken.
        cp.cuda.runtime.getDeviceCount()

        a = cp.random.randn(size, size, dtype=cp.float32)
        b = cp.random.randn(size, size, dtype=cp.float32)

        start = time.time()
        for _ in range(iterations):
            c = a @ b
        cp.cuda.Stream.null.synchronize()
        elapsed = time.time() - start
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
    print(f"GPU workload: ok ({iterations} matmuls, {elapsed:.2f}s, norm={checksum:.3f})", flush=True)


if __name__ == "__main__":
    main()
