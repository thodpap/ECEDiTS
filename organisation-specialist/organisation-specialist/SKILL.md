---
name: organisation-specialist
description: Expert in ECEDiTS (Edge-Cloud Energy-aware Distributed Task Scheduling) orchestration, auction workflows, and troubleshooting. Use when you need to diagnose errors in the bidding process, verify system health across global and local orchestrators, or understand the energy-aware scheduling logic.
---

# Organisation Specialist

This skill provides specialized knowledge and procedures for managing the ECEDiTS system.

## Core Expertise

- **Global Orchestrator**: Manages gRPC/FastAPI services, Vickrey auctions, and Blockchain integration.
- **Local Orchestrators (CPU/GPU)**: Handles worker evaluations, bid calculation (`find_price`), and task dispatching.
- **Workers**: Manages Docker-based workload execution and real-time telemetry collection.

## Procedures

### 1. System Health Audit
When asked to check "what's happening" or "why things are failing":
1.  **Global Level**: Check `orchestrator_logs` and `active_clusters` in the `auctionDB` MySQL database.
2.  **Cluster Level**: Ping local orchestrators and verify their registration status.
3.  **Worker Level**: Check worker `/status` endpoints to ensure they are online and "free".

### 2. Bidding Process Debugging
If auctions are closing without bids:
1.  Verify the workload type matches available clusters.
2.  Check if local orchestrators are receiving the trigger (`/trigger_bidding`).
3.  Inspect the `find_price.py` logic:
    - Is `ollama` running?
    - Are benchmark CSVs present?
    - Is the PyTorch model loading correctly?
    - **Note**: Model names are sanitized by stripping `GPU::` and `CPU::` prefixes before benchmarking.

### 4. Worker Integrity
- **Image Consistency**: Workers use `WORKLOAD_IMAGE` env var. CPU workers default to `pkrimitsas/knapsack-solver:latest`, GPU workers to `ecedits/gpu-workload:latest`.
- **Metric Collection**: Workers explicitly wait for container completion to ensure full telemetry capture.

### 3. Auction Verification
To verify the Vickrey auction:
1.  Query the `bids` table in `auctionDB` for the specific `workload_id`.
2.  Check the `auctions` table for the winner and `final_price`.
3.  Confirm that `final_price` matches the price of the second-lowest bidder.

## Reference Material

- **Architecture**: See [references/architecture.md](references/architecture.md) for component details.
- **Workflow**: See [references/workflow.md](references/workflow.md) for the end-to-end process.
- **Troubleshooting**: See [references/troubleshooting.md](references/troubleshooting.md) for common failure modes and fixes.
