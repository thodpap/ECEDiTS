FROM nvidia/cuda:12.8.1-runtime-ubuntu22.04

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN pip3 install --no-cache-dir --upgrade pip && \
    pip3 install --no-cache-dir \
    cupy-cuda12x \
    numpy

COPY gpu_workload.py /app/gpu_workload.py

CMD ["python3", "/app/gpu_workload.py"]
