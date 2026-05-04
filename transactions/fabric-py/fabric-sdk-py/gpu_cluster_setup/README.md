# GPU Cluster Setup: Centralized Resource Management

The GPU Cluster in the ECEDiTS network utilizes a "Cluster Brain" (Local Orchestrator) to aggregate hardware capabilities and coordinate bidding for a pool of worker nodes.

## Architecture

### The Cluster-Brain Pattern
The `local_orchestrator.py` acts as the centralized supervisor for the cluster. This allows for:
- **Centralized AI Scoring**: The Ollama model runs only on the orchestrator. When a workload is announced, the orchestrator queries its workers, performs hardware normalization and scoring locally, and picks the best candidate.
- **Unified Bidding**: The cluster appears as a single bidding entity to the Global Orchestrator.
- **Resource Abstraction**: Scheduling and health monitoring are handled internally by the local brain.

### Telemetry & Monitoring
1. **Live History**: Workers sample GPU metrics (utilization, memory, temperature, power) every 10 seconds via `nvidia-smi` and POST them to the Local Orchestrator.
2. **Aggregate Metrics**: Post-execution, workers calculate total averages and finalize the record in the Local Orchestrator's MariaDB database.

## Technical Implementation

### Bidding Flow
1. **Trigger**: An external signal (or the orchestrator's polling) triggers `POST /trigger_bidding/{workload_id}`.
2. **Discovery**: The orchestrator pings configured `WORKER_HOSTS` on `/status` to find available (`free`) workers.
3. **Scoring**: For each free worker, the orchestrator runs the `find_price` logic, spawning a local Ollama instance to match GPU names to benchmark scores.
4. **Best-Fit**: The orchestrator selects the worker with the most competitive bid.
5. **Global Bid**: A single bid is submitted to the Global Orchestrator.
6. **Command**: Upon winning, the orchestrator sends a `POST /run_workload` command to the selected worker.

## Configuration

### Environment Variables
- **Local Orchestrator**:
  - `WORKER_HOSTS`: Comma-separated list of worker URLs (e.g., `http://gpu_worker_1:8002`).
  - `ORCHESTRATOR_URL`: URL of the Global Orchestrator API.
- **Workers**:
  - `GPU_MODEL`: Manual override for GPU name (e.g., `NVIDIA GeForce RTX 3080 Ti`). If omitted, the worker auto-detects via `nvidia-smi`.
  - `LOCATION`: Physical location (e.g., `Athens`).
  - `WORKER_PORT`: API port (default `8002`).

### Deployment
Run the cluster using Docker Compose:
```bash
docker compose up --build
```
The orchestrator container will automatically install the Ollama CLI and initialize the MariaDB database.
