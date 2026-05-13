# CPU Cluster Setup: Hierarchical Resource Management

The CPU Cluster represents a specialized computational cell within the ECEDiTS network. It employs a "Cluster Brain" (Local Orchestrator) to manage a pool of subordinate worker nodes.

## Analytical Architecture

### The Cluster-Brain Pattern
Instead of each worker acting independently, the `local_orchestrator.py` acts as a centralized supervisor. This hierarchy allows for:
- **Telemetry Aggregation:** Workers report high-resolution data to the brain, which then performs statistical reduction (averaging) before potentially reporting upward to the global level.
- **Resource Abstraction:** The Global Orchestrator sees the cluster as a single bidding entity, while the Local Orchestrator handles the internal scheduling and logging.

### Telemetry Strategy: High-Resolution vs. Aggregate
The dual-table CSV database strategy addresses two distinct analytical needs:
1. **`workload_metrics_history` (The "Black Box"):** By capturing metrics every 10 seconds, the system provides a forensic level of detail. This allows for identifying thermal throttling points, power spikes, or core under-utilization during a job.
2. **`workload_averages` (The "Benchmark"):** This table provides the high-level KPIs needed for long-term capacity planning and cost estimation.

## Technical Implementation

### Power Consumption Modeling
In containerized environments where direct hardware access (RAPL) is restricted, the CPU worker employs a dynamic linear model for Watts:
- `P(total) = P(base) + (P(max) - P(base)) * (U(cpu) / 100)`
This allows for a consistent power metric even across heterogeneous hardware where direct sensor readings might be unavailable.

### Multiprocessing Isolation
The monitoring logic is decoupled from the workload execution via Python's `multiprocessing` module. This ensures that:
- Telemetry collection does not interfere with the performance of the workload.
- If a workload container crashes, the monitoring process can still finalize and report the failure state.

## Operational Flow

1. **Bidding:** The worker queries the Global Orchestrator for workload requirements.
2. **Execution:** Upon winning, the worker launches the requested Docker container.
3. **Observation:** A parallel process samples CPU temperature, core usage, and power every 10 seconds.
4. **Reporting:** Each sample is POSTed to the Local Orchestrator's CSV database.
5. **Finalization:** Post-execution, the worker calculates total averages and updates the Local Orchestrator.

## Configuration & Deployment

- **Containerization:** The `Dockerfile.orchestrator` manages the CSV database lifecycle, while `Dockerfile.worker` focuses on execution.
- **Persistence:** Volume mapping to `./cpu_db_data` ensures that the cluster's internal "memory" is preserved across reboots.
